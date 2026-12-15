"""
# Name:        i18n
# Purpose:     interface language (English / French)
#
#
# Author:      Yannish RAMGULAM
#
# Created:     14/12/2026
# Copyright:   (c) Yannish Ramgulam 2024
# Licence:     <your licence>

The French text written in the code is the key: tr("Fermer") gives "Close" in English
and "Fermer" in French. Values are filled in with str.format:

    tr("Fiche « {espece} » supprimée", espece=name)
    trn(count, "{n} résultat", "{n} résultats")     # singular / plural, {n} = count

The language is read from config.json ("language": "en" or "fr") when the window opens
and changed with Settings > Language (applied at the next start). Pure Python, no Qt:
also used by background threads (WoRMS) and by geo.py.

To add a text: write it in French in the code inside tr(), and add its English version to EN.
"""

#!usr/bin/env python

import os
import logging
logger = logging.getLogger(__name__)

LANGUAGES = {"en": "English", "fr": "Français"}     # names shown in the Language menu
DEFAULT_LANGUAGE = "en"
# user manual of each language, in ui/manual (built by tools/build_manual.py from the .md of the same name)
MANUALS = {"en": "manual_en.html", "fr": "manuel.html"}

_language = DEFAULT_LANGUAGE
_missing = set()                # French texts without English, logged once
_qt_translator = None           # kept alive while installed


def set_language(code):
    """
    Interface language for the texts created from now on ("en" or "fr"; unknown -> default)
    """
    global _language
    if code not in LANGUAGES:
        logger.warning("Unknown language %r, using %s", code, DEFAULT_LANGUAGE)
        code = DEFAULT_LANGUAGE
    _language = code
    logger.info("Interface language: %s", code)


def language():
    return _language


def tr_for(code, text, **values):
    """
    `text` (French) in language `code`, values filled in
    """
    if code == "en" and text:
        translated = EN.get(text)
        if translated is None:
            if text not in _missing:
                _missing.add(text)
                logger.warning("No English text for %r", text)
            translated = text
        text = translated
    return text.format(**values) if values else text


def tr(text, **values):
    """
    `text` (French) in the interface language, values filled in
    """
    return tr_for(_language, text, **values)


def trn(n, one, many, **values):
    """
    Singular or plural text for the number n (available as {n}).
    French uses the singular for 0 and 1, English only for 1.
    """
    plural = n > 1 if _language == "fr" else n != 1
    return tr(many if plural else one, n=n, **values)


def install_qt_translator(app):
    """
    French: Qt's own texts (print preview, file dialogs, standard buttons) in French too.
    English needs nothing: it is Qt's language.
    """
    global _qt_translator
    if _language != "fr":
        return
    from PyQt5.QtCore import QLibraryInfo, QTranslator
    translator = QTranslator(app)
    folder = QLibraryInfo.location(QLibraryInfo.TranslationsPath)
    if translator.load("qtbase_fr", folder) or translator.load("qtbase_fr", os.path.join(folder, "translations")):
        app.installTranslator(translator)
        _qt_translator = translator
    else:
        logger.info("Qt French translation not found in %s", folder)

#--------------------------------------------------------------------------------------------
#                                   English texts
#--------------------------------------------------------------------------------------------

EN = {
    # ---- shell record fields
    "Famille": "Family",
    "Espèce": "Species",
    "Variante": "Variant",
    "Auteur": "Author",
    "Localité": "Locality",
    "Stockage": "Storage",
    "Taille": "Size",
    "Valeur estimée": "Estimated value",
    "Prix acheté": "Price paid",
    "Commentaire": "Comment",
    "Photo": "Photo",
    "Position": "Position",
    "Latitude": "Latitude",
    "Longitude": "Longitude",
    # examples shown in the empty fields while editing
    "ex. Cypraeidae": "e.g. Cypraeidae",
    "ex. Cypraea tigris": "e.g. Cypraea tigris",
    "Automatique": "Automatic",
    "ex. Linnaeus, 1758": "e.g. Linnaeus, 1758",
    "ex. Philippines, Cebu, plage, 2 m de fond": "e.g. Philippines, Cebu, beach, 2 m deep",
    "ex. Boîte 3, tiroir 2": "e.g. Box 3, drawer 2",
    "ex. 65 mm": "e.g. 65 mm",
    "ex. 25 {currency}": "e.g. 25 {currency}",
    "ex. 15 {currency}": "e.g. 15 {currency}",
    "ex. Trouvée vivante, belles couleurs, petit défaut au bord": "e.g. Found alive, bright colours, small chip on the lip",

    # ---- common words
    "Annuler": "Cancel",
    "Fermer": "Close",
    "Ouvrir": "Open",
    "Supprimer": "Delete",
    "Enregistrer": "Save",
    "Restaurer": "Restore",
    "Effacer": "Clear",
    "Erreur": "Error",
    "Avertissement": "Warning",
    "Information": "Information",
    "Base de données initialisée.\n\nUne nouvelle base vide a été créée :\n{path}":
        "Database initialised.\n\nA new empty database has been created:\n{path}",
    "Collection": "Collection",
    "Variante {variante}": "Variant {variante}",
    "{famille} · {espece} · variante {variante}": "{famille} · {espece} · variant {variante}",
    "Afficher dans la collection": "Show in the collection",
    "Glissez pour zoomer · double-cliquez pour revoir toute la carte":
        "Drag to zoom · double-click to see the whole map again",
    "Pas de photo": "No photo",
    "Base Spira": "Spira database",
    "Tous les fichiers": "All files",

    # ---- main window: header and menus (theme.py, spira.py)
    "Fichier": "File",
    "À propos": "About",
    "Sauvegarder la base…": "Back up the database…",
    "À propos de Spira": "About Spira",
    "Spira est un logiciel libre, distribué sous la licence publique générale GNU, version 3.":
        "Spira is free software, released under the GNU General Public License, version 3.",
    "Il est fourni SANS AUCUNE GARANTIE.": "It comes with ABSOLUTELY NO WARRANTY.",
    "Code source :": "Source code:",
    "Licence :": "License:",
    "Le texte de la licence est aussi dans le fichier LICENSE, dans le dossier de Spira.":
        "The license text is also in the LICENSE file, in the Spira folder.",
    "entrées": "entries",
    "Base v": "Database v",
    "Mise à jour": "Updated",
    "Sauvegarder la base": "Back up the database",
    "Aide": "Help",
    "Ouvrir le manuel d'utilisation (touche F1)": "Open the user manual (F1 key)",
    "Imprimer la fiche…": "Print the record…",
    "Imprimer le catalogue…": "Print the catalogue…",
    "Exporter la collection vers Excel…": "Export the collection to Excel…",
    "Outils": "Tools",
    "Statistiques…": "Statistics…",
    "Recherche avancée…": "Advanced search…",
    "Restaurer une sauvegarde…": "Restore a backup…",
    "Ouvrir le dossier des sauvegardes": "Open the backups folder",
    "Manuel d'utilisation": "User manual",
    "Paramètres": "Settings",
    "Langue": "Language",
    "Thème": "Theme",
    "Système": "System",
    "Clair": "Light",
    "Sombre": "Dark",
    "Devise": "Currency",
    "Euro (€)": "Euro (€)",
    "Livre sterling (£)": "Pound sterling (£)",
    "Dollar ($)": "Dollar ($)",
    "Franc suisse (CHF)": "Swiss franc (CHF)",
    "Autre…": "Other…",
    "Autre ({currency})…": "Other ({currency})…",

    # ---- main window: collection card
    "Rechercher une famille…": "Search a family…",
    "Rechercher une espèce…": "Search a species…",
    "FAMILLE": "FAMILY",
    "ESPÈCE": "SPECIES",
    "VAR.": "VAR.",
    "Nouvelle": "New",
    "Modifier": "Edit",
    "{n} résultat": "{n} result",
    "{n} résultats": "{n} results",

    # ---- main window: description card
    "Lecture": "Viewing",
    "Édition": "Editing",
    "Numéro de variante calculé automatiquement": "Variant number, computed automatically",
    "Vérifier le nom": "Check name",
    "Comparer la famille, l'espèce et l'auteur avec WoRMS,\n"
    "le registre mondial des espèces marines (connexion internet nécessaire)":
        "Compare the family, species and author with WoRMS,\n"
        "the World Register of Marine Species (internet connection needed)",
    "Imprimer": "Print",
    "Imprimer la fiche de ce coquillage (ou l'enregistrer en PDF)": "Print this shell's record (or save it as PDF)",
    "Nouvelle entrée": "New entry",
    "Aucune sélection": "No selection",
    "Photo et carte : cliquez pour modifier.": "Photo and map: click to change.",
    "Cliquez sur Modifier pour éditer.": "Click Edit to make changes.",
    "Sélectionnez un coquillage dans la collection.": "Select a shell in the collection.",
    "Recherche…": "Searching…",

    # ---- main window: photo and map cards
    "Localisation": "Location",
    "Zone": "Zone",
    "Tracer un rectangle sur la carte pour afficher\nles coquillages trouvés dans cette zone":
        "Draw a rectangle on the map to show\nthe shells found in that zone",
    "2e photo": "2nd photo",
    "Retirer la 2e": "Remove the 2nd",
    "Retirer la deuxième photo": "Remove the second photo",
    "Ajouter une deuxième photo, affichée à côté de la première\n(par exemple l'autre face du coquillage)":
        "Add a second photo, shown beside the first one\n(for example the other side of the shell)",
    "Cliquez sur une photo pour la remplacer": "Click a photo to replace it",
    "Cliquez pour remplacer": "Click to replace",
    "Cliquez sur une photo pour l'agrandir": "Click a photo to enlarge it",
    "Cliquez pour agrandir": "Click to enlarge",
    "Cliquez ici pour ajouter une photo": "Click here to add a photo",
    "Cliquez pour déplacer · {coords}": "Click to move · {coords}",
    "Cliquez sur la carte pour placer": "Click on the map to place",
    "Position non définie": "Position not set",

    # ---- main window: status bar
    "Annuler la suppression": "Undo delete",
    "Mode édition — modifications non enregistrées": "Editing — changes not saved",
    "Nouvelle entrée — pas encore enregistrée": "New entry — not saved yet",
    "Prêt · {n} coquillage dans la base": "Ready · {n} shell in the database",
    "Prêt · {n} coquillages dans la base": "Ready · {n} shells in the database",
    "Fiche « {espece} » supprimée": "Record \"{espece}\" deleted",
    "Fiche restaurée": "Record restored",
    "Fiche enregistrée": "Record saved",
    "Base sauvegardée": "Database backed up",
    "Fiche mise à jour d'après WoRMS : pensez à enregistrer": "Record updated from WoRMS: remember to save",
    "Collection filtrée sur la famille {famille}": "Collection filtered on the family {famille}",
    "Recherche avancée : {n} résultat": "Advanced search: {n} result",
    "Recherche avancée : {n} résultats": "Advanced search: {n} results",
    "Recherche effacée : toute la collection est affichée": "Search cleared: the whole collection is shown",
    "{n} fiche à compléter": "{n} record to complete",
    "{n} fiches à compléter": "{n} records to complete",
    "Tracez un rectangle sur la carte (cliquez, glissez, relâchez)": "Draw a rectangle on the map (click, drag, release)",
    "{n} coquillage dans la zone": "{n} shell in the zone",
    "{n} coquillages dans la zone": "{n} shells in the zone",
    "Manuel ouvert dans le navigateur": "Manual opened in the web browser",
    "Sauvegarde restaurée : {n} coquillage": "Backup restored: {n} shell",
    "Sauvegarde restaurée : {n} coquillages": "Backup restored: {n} shells",
    "Collection exportée : {name}": "Collection exported: {name}",
    "La langue sera changée au prochain démarrage de Spira": "The language will change the next time Spira starts",

    # ---- main window: search banner
    "Fiches à compléter : {description} ({count}). Choisissez une fiche, puis cliquez sur Modifier.":
        "Records to complete: {description} ({count}). Choose a record, then click Edit.",
    "Bravo ! Il n'y a plus de fiche {description}.": "Well done! There is no record {description} left.",
    "Carte : {n} coquillage dans la {description}": "Map: {n} shell in the {description}",
    "Carte : {n} coquillages dans la {description}": "Map: {n} shells in the {description}",
    "Recherche avancée : {description}": "Advanced search: {description}",
    "famille « {text}… »": "family \"{text}…\"",
    "espèce « {text}… »": "species \"{text}…\"",

    # ---- main window: messages
    "Supprimer la fiche « {espece} » (variante {variante}) ?": "Delete the record \"{espece}\" (variant {variante})?",
    "Vous pourrez annuler la suppression pendant quelques secondes.": "You can undo the delete for a few seconds.",
    "Modifications non enregistrées": "Unsaved changes",
    "Voulez-vous enregistrer les modifications de cette fiche ?": "Do you want to save the changes to this record?",
    "Ne pas enregistrer": "Don't save",
    "Continuer l'édition": "Keep editing",
    "La famille et l'espèce sont obligatoires.": "Family and species are required.",
    "Ajoutez une photo (cliquez sur la zone de la photo).": "Add a photo (click on the photo area).",
    "Aucune fiche sélectionnée.": "No record selected.",
    "Choisir une photo": "Choose a photo",
    "Images": "Images",
    "Impossible d'ouvrir l'image {filename}": "Cannot open the image {filename}",
    "Écrivez d'abord le nom de l'espèce, puis cliquez sur « Vérifier le nom ».":
        "First write the species name, then click \"Check name\".",
    "\n\nAstuce : écrivez aussi le genre (par exemple « Cypraea tigris ») : WoRMS pourra alors corriger l'orthographe.":
        "\n\nTip: also write the genus (for example \"Cypraea tigris\"): WoRMS can then correct the spelling.",
    " dans la famille {famille}": " in the family {famille}",
    "WoRMS ne connaît pas l'espèce « {espece} »{family}.{hint}": "WoRMS does not know the species \"{espece}\"{family}.{hint}",
    "Imprimer le catalogue": "Print the catalogue",
    "La liste affiche une sélection. Que voulez-vous imprimer ?": "The list shows a selection. What do you want to print?",
    "Toute la collection ({count})": "The whole collection ({count})",
    "La liste affichée ({count})": "The displayed list ({count})",
    "La collection est vide : rien à imprimer.": "The collection is empty: nothing to print.",
    "Le manuel d'utilisation est introuvable.": "The user manual cannot be found.",
    "Restaurer une sauvegarde": "Restore a backup",
    "Remplacer la collection actuelle ({current} coquillages) par cette sauvegarde ({chosen} coquillages) ?":
        "Replace the current collection ({current} shells) with this backup ({chosen} shells)?",
    "La collection actuelle sera d'abord sauvegardée : vous pourrez la retrouver dans Outils > Restaurer une sauvegarde.":
        "The current collection is backed up first: you will find it in Tools > Restore a backup.",
    "La restauration a échoué :\n{error}": "The restore failed:\n{error}",
    "Collection coquillages {date}": "Shell collection {date}",
    "Exporter la collection": "Export the collection",
    "Classeur Excel": "Excel workbook",
    "Impossible d'enregistrer le fichier :\n{error}\n\nS'il est ouvert dans Excel, fermez-le et réessayez.":
        "Cannot save the file:\n{error}\n\nIf it is open in Excel, close it and try again.",
    "Exportation terminée": "Export complete",
    "{n} coquillage exporté dans :\n{filename}": "{n} shell exported to:\n{filename}",
    "{n} coquillages exportés dans :\n{filename}": "{n} shells exported to:\n{filename}",
    "Voulez-vous ouvrir le fichier maintenant ?": "Do you want to open the file now?",
    "Spira doit redémarrer pour changer de langue. Redémarrer maintenant ?":
        "Spira needs to restart to change the language. Restart now?",
    "Redémarrer maintenant": "Restart now",
    "Plus tard": "Later",
    "Spira n'a pas pu redémarrer. Relancez-le pour changer de langue.":
        "Spira could not restart. Start it again to change the language.",
    "Spira doit redémarrer pour changer de thème. Redémarrer maintenant ?":
        "Spira needs to restart to change the theme. Restart now?",
    "Le thème sera changé au prochain démarrage de Spira": "The theme will change the next time Spira starts",
    "Spira n'a pas pu redémarrer. Relancez-le pour changer de thème.":
        "Spira could not restart. Start it again to change the theme.",
    "Symbole ou code de la devise des prix (ex. ¥, JPY) :":
        "Symbol or code of the currency of the prices (e.g. ¥, JPY):",
    "Devise des prix : {currency}": "Currency of the prices: {currency}",

    # ---- advanced search (class_search.py)
    "ex. Conidae": "e.g. Conidae",
    "ex. textile": "e.g. textile",
    "ex. 2": "e.g. 2",
    "ex. philippines": "e.g. philippines",
    "ex. vitrine": "e.g. cabinet",
    "ex. >100": "e.g. >100",
    "ex. 10-50": "e.g. 10-50",
    "Tous": "All",
    "Avec": "With",
    "Sans": "Without",
    "{label} contient « {value} »": "{label} contains \"{value}\"",
    "avec {label}": "with {label}",
    "sans {label}": "without {label}",
    "zone {lat_min} – {lat_max}, {lon_min} – {lon_max}": "zone {lat_min} – {lat_max}, {lon_min} – {lon_max}",
    "Recherche avancée": "Advanced search",
    "Remplissez un ou plusieurs champs. Seules les fiches qui correspondent à tous les champs remplis "
    "seront affichées. Majuscules et accents sont ignorés.":
        "Fill in one or more fields. Only the records that match every filled field "
        "are shown. Case and accents are ignored.",
    "· plus de &gt;100 · moins de &lt;20 · entre 10-50": "· more than &gt;100 · less than &lt;20 · between 10-50",
    "Effacer les champs": "Clear the fields",
    "Format non reconnu : {fields}": "Format not recognised: {fields}",
    "Aucun champ rempli : les {count} fiches de la zone de la carte seront affichées":
        "No field filled in: the {count} records in the map zone will be shown",
    "Aucun champ rempli : les {count} fiches seront affichées": "No field filled in: all {count} records will be shown",
    "Aucun coquillage ne correspond": "No shell matches",
    "{n} coquillage trouvé": "{n} shell found",
    "{n} coquillages trouvés": "{n} shells found",

    # ---- statistics (class_stats.py)
    "Statistiques de la collection": "Collection statistics",
    "Calculées sur les {count} fiches de la base": "Computed from the {count} records in the database",
    "coquillages": "shells",
    "familles": "families",
    "espèces": "species",
    "valeur estimée": "estimated value",
    "total acheté": "total paid",
    "{n} fiche sans prix": "{n} record without a price",
    "{n} fiches sans prix": "{n} records without a price",
    "Familles": "Families",
    "cliquez pour afficher dans la collection": "click to show in the collection",
    "Aucune fiche dans la base.": "No record in the database.",
    "{name} : {shells} coquillage(s), {species} espèce(s)": "{name}: {shells} shell(s), {species} species",
    ", valeur estimée {value}": ", estimated value {value}",
    "\nCliquez pour afficher cette famille dans la collection": "\nClick to show this family in the collection",
    "{n} coquillage": "{n} shell",
    "{n} coquillages": "{n} shells",
    "{n} espèce": "{n} species",
    "{n} espèces": "{n} species",
    "Carte de la collection": "Collection map",
    "{n} fiche localisée sur {total}": "{n} of {total} record located",
    "{n} fiches localisées sur {total}": "{n} of {total} records located",
    "Les plus précieux": "Most valuable",
    "Aucune valeur estimée n'est renseignée.": "No estimated value is filled in.",
    "Aucun prix acheté n'est renseigné.": "No price paid is filled in.",
    "Classer selon la valeur estimée": "Rank by estimated value",
    "Classer selon le prix acheté": "Rank by price paid",
    "estimé": "estimated",
    "acheté": "paid",
    ", acheté {value}": ", paid {value}",
    "Cliquez pour afficher ce coquillage": "Click to show this shell",
    "Fiches à compléter": "Records to complete",
    "cliquez pour voir les fiches incomplètes": "click to see the incomplete records",
    "Cliquez pour afficher la fiche sans {label} dans la collection":
        "Click to show the record without {label} in the collection",
    "Cliquez pour afficher les {n} fiches sans {label} dans la collection":
        "Click to show the {n} records without {label} in the collection",
    "{label} : toutes les fiches sont complètes": "{label}: all records are complete",
    "Complet": "Complete",
    "Voir la {n} ›": "See {n} ›",
    "Voir les {n} ›": "See {n} ›",

    # ---- printing (class_print.py)
    "LOCALISATION": "LOCATION",
    "Imprimé le {date}": "Printed on {date}",
    "{n} famille": "{n} family",
    "{n} familles": "{n} families",
    "imprimé le {date}": "printed on {date}",
    "Catalogue de la collection": "Collection catalogue",
    "Sélection : {note}": "Selection: {note}",
    "  (suite)": "  (continued)",
    "page {number} / {total}": "page {number} / {total}",
    "sans photo": "no photo",
    "PRIX EST.": "VALUE",          # narrow column: "EST. PRICE" does not fit
    "LOCALITÉ": "LOCALITY",
    "STOCKAGE": "STORAGE",
    "TAILLE": "SIZE",
    "Aperçu avant impression": "Print preview",

    # ---- WoRMS (class_worms.py)
    "WoRMS met trop de temps à répondre. Réessayez plus tard.": "WoRMS is taking too long to answer. Try again later.",
    "WoRMS a répondu par une erreur ({code}). Réessayez plus tard.": "WoRMS answered with an error ({code}). Try again later.",
    "WoRMS ne répond pas. Réessayez plus tard.": "WoRMS is not answering. Try again later.",
    "Impossible de joindre WoRMS.\nVérifiez que l'ordinateur est connecté à internet.":
        "Cannot reach WoRMS.\nCheck that the computer is connected to the internet.",
    "La connexion à WoRMS a échoué. Réessayez plus tard.": "The connection to WoRMS failed. Try again later.",
    "La réponse de WoRMS est illisible. Réessayez plus tard.": "The answer from WoRMS cannot be read. Try again later.",
    "Écrivez d'abord le nom de l'espèce.": "First write the species name.",
    "La vérification du nom a échoué. Réessayez plus tard.": "The name check failed. Try again later.",
    "Nom accepté": "Accepted name",
    " (orthographe corrigée)": " (spelling corrected)",
    "Nom actuel de « {old} »": "Current name of \"{old}\"",
    "Vérifier le nom avec WoRMS": "Check the name with WoRMS",
    "Recherche de « {espece} »{famille} dans le registre mondial des espèces marines.":
        "Searching for \"{espece}\"{famille} in the World Register of Marine Species.",
    "Plusieurs espèces correspondent. Choisissez la bonne :": "Several species match. Choose the right one:",
    "Mettre à jour la fiche": "Update the record",
    "(vide)": "(empty)",
    "{label} :  {old}  →  {value}": "{label}:  {old}  →  {value}",
    "À mettre à jour dans la fiche :": "To update in the record:",
    "La fiche correspond déjà à ce nom.": "The record already matches this name.",
    "Voir cette espèce sur le site de WoRMS": "See this species on the WoRMS website",

    # ---- backups (class_backup.py)
    "Avant une restauration": "Before a restore",
    "Sauvegarde automatique (au démarrage)": "Automatic backup (at start-up)",
    "Avant la dernière suppression": "Before the last delete",
    "Avant la mise à jour de la base": "Before the database upgrade",
    "{date} à {time}": "{date} at {time}",
    "Choisissez la version de la collection à remettre en place. La collection actuelle ({count}) "
    "sera d'abord sauvegardée : vous pourrez revenir en arrière.":
        "Choose the version of the collection to put back. The current collection ({count}) "
        "is backed up first: you can go back.",
    "Aucune sauvegarde trouvée.": "No backup found.",
    "Choisir un autre fichier…": "Choose another file…",
    "Choisir une sauvegarde": "Choose a backup",
    "Fichier non reconnu": "File not recognised",
    "Ce fichier n'est pas une sauvegarde de collection Spira.": "This file is not a Spira collection backup.",

    # ---- record pop-up (class_entry_popup.py)
    "Fiche : {espece}": "Record: {espece}",
    "Cliquez pour voir la photo en grand": "Click to see the photo full size",
    "Cliquez sur la photo pour l'agrandir": "Click the photo to enlarge it",

    # ---- photo viewer (class_viewer.py)
    "Photo précédente (flèche gauche)": "Previous photo (left arrow)",
    "Photo suivante (flèche droite)": "Next photo (right arrow)",
    "Flèches ← → pour passer d'une photo à l'autre · cliquez n'importe où ou appuyez sur Échap pour fermer":
        "Arrows ← → to go from one photo to the other · click anywhere or press Esc to close",
    "Cliquez n'importe où ou appuyez sur Échap pour fermer": "Click anywhere or press Esc to close",
    "{caption} · photo {index}/{count}": "{caption} · photo {index}/{count}",
    "Photo {index}/{count}": "Photo {index}/{count}",
    "Impossible d'afficher cette photo": "Cannot display this photo",

    # ---- map (class_map.py)
    "Amérique du Nord": "North America",
    "Amérique du Sud": "South America",
    "Europe": "Europe",
    "Afrique": "Africa",
    "Asie": "Asia",
    "Océanie": "Oceania",
    "Océan Pacifique": "Pacific Ocean",
    "Océan Atlantique": "Atlantic Ocean",
    "Océan Indien": "Indian Ocean",
    "Océan Arctique": "Arctic Ocean",
}
