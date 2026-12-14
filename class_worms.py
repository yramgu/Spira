"""
# Name:        class_worms
# Purpose:     check a shell name against WoRMS (World Register of Marine Species)
#
#
# Author:      Yannish RAMGULAM
#
# Created:     22/11/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

WoRMS (https://www.marinespecies.org) is the reference list of marine species names. Its REST
web service gives, for a name: the spelling, the author, the family and, when the name has
been replaced, the current ("accepted") name.

The Espece field holds either the species epithet alone ("tigris") or genus + species
("Lambis scorpius"); both are handled:
    genus + species : fuzzy name matching (corrects the spelling)
    epithet alone   : every name ending with that epithet, kept to the shell's family

The lookup runs in a background thread with short timeouts, so the window never freezes;
being offline, a slow or failing server only gives a message.
"""

#!usr/bin/env python

import json
import socket
import threading
import time
import http.client
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

import logging
logger = logging.getLogger(__name__)

from PyQt5.QtCore import Qt, QObject, pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QListWidget,
                             QListWidgetItem, QPushButton, QVBoxLayout)

import theme
from i18n import tr

#--------------------------------------------------------------------------------------------
#                                   Web service
#--------------------------------------------------------------------------------------------

API = "https://www.marinespecies.org/rest"
TAXON_URL = "https://www.marinespecies.org/aphia.php?p=taxdetails&id={}"
USER_AGENT = "Spira shell collection"
TIMEOUT = 10            # seconds, one request
DEADLINE = 40           # seconds, a whole lookup (several requests)
PAGE_SIZE = 50          # WoRMS gives names 50 at a time
MAX_PAGES = 10          # epithet search: at most 500 names
MAX_CANDIDATES = 8
SPECIES_RANKS = {"Species", "Subspecies"}


class WormsError(Exception):
    """
    A lookup that could not be done; the text is shown to the user
    """


def _get(path, params, deadline):
    """
    JSON answer of one WoRMS request ([] when WoRMS has nothing: HTTP 204)
    """
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise WormsError(tr("WoRMS met trop de temps à répondre. Réessayez plus tard."))
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=min(TIMEOUT, remaining)) as response:
            if response.status == 204:
                return []
            body = response.read()
    except urllib.error.HTTPError as error:
        logger.warning("WoRMS HTTP error %s for %s", error.code, url)
        raise WormsError(tr("WoRMS a répondu par une erreur ({code}). Réessayez plus tard.", code=error.code))
    except urllib.error.URLError as error:
        logger.warning("WoRMS unreachable: %s", error.reason)
        if isinstance(error.reason, (socket.timeout, TimeoutError)):
            raise WormsError(tr("WoRMS ne répond pas. Réessayez plus tard."))
        raise WormsError(tr("Impossible de joindre WoRMS.\nVérifiez que l'ordinateur est connecté à internet."))
    except (socket.timeout, TimeoutError):
        logger.warning("WoRMS timeout for %s", url)
        raise WormsError(tr("WoRMS ne répond pas. Réessayez plus tard."))
    except (OSError, http.client.HTTPException) as error:      # connection reset, SSL, ...
        logger.warning("WoRMS connection failed: %s", error)
        raise WormsError(tr("La connexion à WoRMS a échoué. Réessayez plus tard."))
    if not body.strip():
        return []
    try:
        return json.loads(body.decode("utf-8"))
    except ValueError:
        raise WormsError(tr("La réponse de WoRMS est illisible. Réessayez plus tard."))


def epithets(name):
    """
    "Cypraea (Aricia) mauritiana" -> ["mauritiana"] (words after the genus, subgenus left out)
    """
    words = [w for w in (name or "").split() if not w.startswith("(")]
    return [w.lower() for w in words[1:]]


@dataclass
class Candidate:
    """
    One species WoRMS proposes, by its accepted (current) name
    """
    aphia_id: int
    name: str                   # accepted scientific name, "Mauritia mauritiana"
    authority: str              # "(Linnaeus, 1758)"
    family: str
    note: str                   # how it relates to what was typed
    family_match: bool = False
    exact: bool = True          # spelling matched exactly
    accepted: bool = False      # what was typed is the accepted name (not an old one)

    @property
    def url(self):
        return TAXON_URL.format(self.aphia_id)


@dataclass
class Result:
    famille: str
    espece: str
    with_genus: bool = False    # the name typed included the genus
    candidates: list = field(default_factory=list)
    error: str = ""


def _match_full_name(words, deadline):
    """
    Genus + species typed: fuzzy match (finds "Lambis scorpius" from "Lambis Scorpious")
    """
    name = " ".join([words[0].capitalize()] + [w.lower() for w in words[1:]])
    answer = _get("AphiaRecordsByMatchNames", [("scientificnames[]", name), ("marine_only", "false")], deadline)
    records = [r for group in (answer or []) for r in (group or []) if isinstance(r, dict)]
    return [r for r in records
            if r.get("rank") in SPECIES_RANKS and len(epithets(r.get("scientificname"))) == len(words) - 1]


def _match_epithet(words, deadline):
    """
    Epithet(s) only: every name ending with them ("% tigris"), page by page
    """
    wanted = [w.lower() for w in words]
    pattern = urllib.parse.quote("% " + " ".join(wanted), safe="")
    records = []
    for page in range(MAX_PAGES):
        batch = _get(f"AphiaRecordsByName/{pattern}",
                     {"like": "false", "marine_only": "false", "offset": 1 + page * PAGE_SIZE}, deadline)
        if not batch:
            break
        records.extend(r for r in batch if isinstance(r, dict))
        if len(batch) < PAGE_SIZE:
            break
    return [r for r in records if r.get("rank") in SPECIES_RANKS and epithets(r.get("scientificname")) == wanted]


def lookup(famille, espece):
    """
    Result of the WoRMS check of a family + species (blocking: run it in a thread)
    """
    famille, espece = (famille or "").strip(), (espece or "").strip()
    words = espece.split()
    if not words:
        raise WormsError(tr("Écrivez d'abord le nom de l'espèce."))
    deadline = time.monotonic() + DEADLINE
    result = Result(famille=famille, espece=espece)

    records = _match_full_name(words, deadline) if len(words) >= 2 else []
    result.with_genus = bool(records)
    if not records:                    # one word, or the first word was not a genus
        records = _match_epithet(words, deadline)

    family = famille.casefold()
    in_family = [r for r in records if family and (r.get("family") or "").casefold() == family]
    if in_family:
        records = in_family
    elif not result.with_genus:
        # epithet alone, family unknown or misspelt: the epithet exists in insects, fish...
        records = [r for r in records if r.get("phylum") == "Mollusca"]

    # one candidate per accepted name (old names and subgenus forms lead to it)
    groups = {}
    for record in records:
        accepted_id = record.get("valid_AphiaID") or record.get("AphiaID")
        groups.setdefault(accepted_id, []).append(record)
    for accepted_id, group in list(groups.items())[:MAX_CANDIDATES * 2]:
        result.candidates.append(_candidate(accepted_id, group, family, deadline))
    result.candidates.sort(key=lambda c: (not c.family_match, not c.accepted, not c.exact, c.name))
    del result.candidates[MAX_CANDIDATES:]
    return result


def _candidate(accepted_id, group, family, deadline):
    """
    Candidate for one accepted name, from the records that led to it
    """
    accepted = next((r for r in group if r.get("AphiaID") == accepted_id), None)
    if accepted is None:
        # only old names were found: the accepted record gives the current family
        try:
            accepted = _get(f"AphiaRecordByAphiaID/{accepted_id}", {}, deadline) or None
        except WormsError:
            accepted = None
    first = group[0]
    name = (accepted or {}).get("scientificname") or first.get("valid_name") or first.get("scientificname")
    authority = (accepted or {}).get("authority") or first.get("valid_authority") or ""
    family_name = (accepted or {}).get("family") or first.get("family") or ""
    exact = all((r.get("match_type") or "exact") == "exact" for r in group)
    direct = any(r.get("AphiaID") == accepted_id for r in group)
    if direct:
        note = tr("Nom accepté") + ("" if exact else tr(" (orthographe corrigée)"))
    else:
        old = first.get("scientificname") or ""
        reason = (first.get("unacceptreason") or first.get("status") or "").strip()
        note = tr("Nom actuel de « {old} »", old=old) + (f" ({reason})" if reason else "")
    return Candidate(aphia_id=int(accepted_id), name=name, authority=authority, family=family_name,
                     note=note, family_match=bool(family) and family_name.casefold() == family, exact=exact,
                     accepted=direct)


def proposed_values(candidate, with_genus):
    """
    Values of the fiche fields for a candidate. The way the species is written is kept:
    genus + species if the user wrote the genus, the epithet alone otherwise.
    """
    words = candidate.name.split()
    espece = candidate.name if with_genus else " ".join(words[1:])
    return {"Famille": candidate.family, "Espece": espece, "Auteur": candidate.authority}

#--------------------------------------------------------------------------------------------
#                                   Background lookup
#--------------------------------------------------------------------------------------------

class WormsLookup(QObject):
    """
    Runs lookup() in a daemon thread (never keeps the application open) and emits
    finished(request_id, Result) in the GUI thread. A Result with `error` set is emitted
    for every failure: nothing is raised to the window.
    """
    finished = pyqtSignal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last_id = 0

    def start(self, famille, espece):
        self._last_id += 1
        threading.Thread(target=self._run, args=(self._last_id, famille, espece), daemon=True).start()
        return self._last_id

    def _run(self, request_id, famille, espece):
        try:
            result = lookup(famille, espece)
        except WormsError as error:
            result = Result(famille=famille, espece=espece, error=str(error))
        except Exception:                                   # never let the thread crash silently
            logger.exception("WoRMS lookup failed")
            result = Result(famille=famille, espece=espece,
                            error=tr("La vérification du nom a échoué. Réessayez plus tard."))
        try:
            self.finished.emit(request_id, result)
        except RuntimeError:                                # window closed meanwhile
            pass

#--------------------------------------------------------------------------------------------
#                                   Dialog
#--------------------------------------------------------------------------------------------

FIELD_LABELS = {"Famille": "Famille", "Espece": "Espèce", "Auteur": "Auteur"}     # translated when shown

def dialog_style():
    """
    Stylesheet of the dialog, in the colours of the current theme
    """
    return f"""
QDialog#wormsDialog {{ background: {theme.SURFACE}; }}
QLabel#wormsTitle {{ font-size: 15pt; font-weight: 700; }}
QLabel#wormsName {{ font-size: 13pt; font-weight: 600; font-style: italic; }}
QFrame#wormsCard {{ background: {theme.SURFACE_ALT}; border: 1px solid {theme.BORDER}; border-radius: 10px; }}
QListWidget {{ border: 1px solid {theme.BORDER}; border-radius: 10px; padding: 4px; }}
QListWidget::item {{ padding: 6px 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {theme.ACCENT_TINT}; color: {theme.ACCENT_HOVER}; }}
"""


class WormsDialog(QDialog):
    """
    What WoRMS proposes for the fiche; the user ticks the fields to update.
    changes() gives {field: value} after exec_() == Accepted.
    """

    def __init__(self, result, current, parent=None):
        super().__init__(parent)
        self.result = result
        self.current = current              # {"Famille": ..., "Espece": ..., "Auteur": ...}
        self.checks = {}
        self.setObjectName("wormsDialog")
        self.setWindowTitle(tr("Vérifier le nom"))
        self.setStyleSheet(dialog_style())
        self.setMinimumWidth(560)

        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 20)
        box.setSpacing(12)
        title = QLabel(tr("Vérifier le nom avec WoRMS"))
        title.setObjectName("wormsTitle")
        box.addWidget(title)
        intro = QLabel(tr("Recherche de « {espece} »{famille} dans le registre mondial des espèces marines.",
                          espece=result.espece, famille=f" ({result.famille})" if result.famille else ""))
        intro.setProperty("role", "muted")
        intro.setWordWrap(True)
        box.addWidget(intro)

        if len(result.candidates) > 1:
            choose = QLabel(tr("Plusieurs espèces correspondent. Choisissez la bonne :"))
            box.addWidget(choose)
            self.list = QListWidget()
            self.list.setWordWrap(True)
            self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            for candidate in result.candidates:
                item = QListWidgetItem(f"{candidate.name}   {candidate.authority}\n"
                                       f"{candidate.family} · {candidate.note}")
                self.list.addItem(item)
            self.list.setMinimumHeight(min(300, 12 + 62 * len(result.candidates)))
            self.list.currentRowChanged.connect(self._show_changes)
            box.addWidget(self.list)
        else:
            self.list = None
            box.addWidget(self._card(result.candidates[0]))

        self.changes_title = QLabel()
        self.changes_title.setProperty("role", "strong")
        box.addWidget(self.changes_title)
        self.changes_box = QVBoxLayout()
        self.changes_box.setSpacing(6)
        box.addLayout(self.changes_box)
        self.link = QLabel()
        self.link.setOpenExternalLinks(True)
        self.link.setTextInteractionFlags(Qt.TextBrowserInteraction)
        box.addWidget(self.link)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close = theme._button(QPushButton(), tr("Fermer"))
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        self.btn_apply = theme._button(QPushButton(), tr("Mettre à jour la fiche"), "check", "primary")
        self.btn_apply.clicked.connect(self.accept)
        buttons.addWidget(self.btn_apply)
        box.addLayout(buttons)

        if self.list is not None:
            self.list.setCurrentRow(0)
        else:
            self._show_changes(0)

    def _card(self, candidate):
        card = QFrame()
        card.setObjectName("wormsCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(2)
        name = QLabel(candidate.name)
        name.setObjectName("wormsName")
        layout.addWidget(name)
        details = QLabel(f"{candidate.authority} · {candidate.family}\n{candidate.note}")
        details.setProperty("role", "muted")
        layout.addWidget(details)
        return card

    def candidate(self):
        row = self.list.currentRow() if self.list is not None else 0
        return self.result.candidates[max(row, 0)]

    def _show_changes(self, row):
        while self.changes_box.count():
            widget = self.changes_box.takeAt(0).widget()
            if widget is not None:
                widget.hide()               # deleteLater alone leaves it drawn until the next loop
                widget.deleteLater()
        self.checks = {}
        candidate = self.candidate()
        proposed = proposed_values(candidate, self.result.with_genus)
        for key, value in proposed.items():
            old = (self.current.get(key) or "").strip()
            if not value or value == old:
                continue
            check = QCheckBox(tr("{label} :  {old}  →  {value}", label=tr(FIELD_LABELS[key]),
                                 old=old or tr("(vide)"), value=value))
            check.setChecked(True)
            check.toggled.connect(self._update_apply)
            self.changes_box.addWidget(check)
            self.checks[key] = (check, value)
        self.changes_title.setText(tr("À mettre à jour dans la fiche :") if self.checks
                                   else tr("La fiche correspond déjà à ce nom."))
        self.link.setText(f'<a href="{candidate.url}" style="color:{theme.ACCENT};">'
                          f'{tr("Voir cette espèce sur le site de WoRMS")}</a>')
        self._update_apply()

    def _update_apply(self, *args):
        self.btn_apply.setEnabled(any(check.isChecked() for check, _ in self.checks.values()))

    def changes(self):
        return {key: value for key, (check, value) in self.checks.items() if check.isChecked()}

#--------------------------------------------------------------------------------------------
#
#--------------------------------------------------------------------------------------------

if __name__ == '__main__':
    pass
