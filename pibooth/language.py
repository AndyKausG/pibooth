# -*- coding: utf-8 -*-

"""Pibooth language handling.
"""

import io
import random
import os
import os.path as osp
from configparser import ConfigParser
from pibooth.utils import LOGGER, open_text_editor


PARSER = ConfigParser()

CURRENT = 'en'  # Dynamically set at startup

VARIANTS_SEPARATOR = '|'

DEFAULT = {
    'br': {
        'delete_button': "Ops, apagar",
        'delete_confirm': "Apagar esta foto?",
        'delete_yes': "Sim, apagar",
        'delete_no': "Não, manter",
        'deleted': "Apagada!",
        'selftest_ok': "Tudo pronto!",
        'selftest_problems': "Verifique:",
        'selftest_camera': "Nenhuma câmera encontrada - verifique o cabo USB e a bateria",
        'selftest_flash': "O flash não disparou - verifique o flash, o disparador e o modo de espera",
        'selftest_capture': "Foto de teste falhou - verifique a câmera",
        'selftest_printer': "Nenhuma impressora encontrada - verifique o cabo USB e a energia",
        'selftest_printer_error': "A impressora informa: {}",
        'selftest_paper': "Restam apenas {} impressões no cassete",
        'selftest_disk': "Disco quase cheio: restam {} GB",
        'selftest_clock': "Relógio errado: {}",
        'intro': "Tirar foto",
        'intro_print': 'Ainda tem como\nimprimir esta\nfoto',
        'choose': "Escolha o formato",
        '1': "1 foto",
        '2': "2 fotos",
        '3': "3 fotos",
        '4': "4 fotos",
        'chosen': "Vamos!",
        'start': "Vamos!",
        'another': "Mais uma?",
        'another_yes': "Sim!",
        'another_no': "Pronto",
        'smile': "Sorria!",
        'processing': "Processando...",
        'print': "Imprimir foto?",
        'print_forget': "Por favor\nremova\nesta foto",
        'finished': "Obrigado!",
        'qrcode': "Suas fotos.\nNo celular.",
        'qrcode_hint': "Aponte a câmera do celular",
        'oops': "Opa! Ocorreu um erro.",
        'pin': "Digite o PIN",
        'pin_wrong': "PIN incorreto",
    },
    'de': {
        'delete_button': "Ups, löschen",
        'delete_confirm': "Wirklich weg damit?",
        'delete_yes': "Ja, weg damit",
        'delete_no': "Nein, behalten",
        'deleted': "Weg ist es!",
        'selftest_ok': "Alles bereit!",
        'selftest_problems': "Bitte prüfen:",
        'selftest_camera': "Keine Kamera gefunden – USB-Kabel und Akku prüfen",
        'selftest_flash': "Der Blitz hat nicht ausgelöst – Blitz, Funkauslöser und Standby prüfen",
        'selftest_capture': "Testfoto fehlgeschlagen – Kamera prüfen",
        'selftest_printer': "Kein Drucker gefunden – USB-Kabel und Strom prüfen",
        'selftest_printer_error': "Drucker meldet: {}",
        'selftest_paper': "Nur noch {} Drucke in der Kassette",
        'selftest_disk': "Speicher fast voll: noch {} GB frei",
        'selftest_clock': "Uhrzeit falsch: {}",
        'intro': "Hier wird gegrinst.|Zeit für ein Foto!|Bereit?",
        'intro_print': "Du kannst dieses\nFoto immer noch\nausdrucken",
        'choose': "Wähle Dein Layout",
        '1': "1 Foto",
        '2': "2 Fotos",
        '3': "3 Fotos",
        '4': "4 Fotos",
        'chosen': "Los geht's!",
        'start': "Drück mich|Los geht's!|Ab ins Bild!",
        'another': "Noch eins?|Eins geht noch!|Nochmal?|Zugabe?",
        'another_yes': "Klar!",
        'another_no': "Fertig",
        'smile': "Bitte lächeln!|Cheese!|Grinsa!|Alle lachen!",
        'processing': "Bearbeitung...|Einen Moment...|Gleich fertig...",
        'print': "Foto drucken?",
        'print_forget': "Dieses Foto\nbitte löschen",
        'finished': "Danke|Danke!|Ihr seid super!|Schön war's!",
        'qrcode': "Deine Bilder.\nAufs Handy.",
        'qrcode_hint': "Handykamera auf den Code, kein WLAN nötig",
        'oops': "Ups! Etwas ist schiefgelaufen",
        'pin': "PIN eingeben",
        'pin_wrong': "Falsche PIN",
    },
    'dk': {
        'delete_button': "Ups, slet",
        'delete_confirm': "Slet dette billede?",
        'delete_yes': "Ja, slet det",
        'delete_no': "Nej, behold det",
        'deleted': "Slettet!",
        'selftest_ok': "Alt klar!",
        'selftest_problems': "Kontroller venligst:",
        'selftest_camera': "Intet kamera fundet - kontroller USB-kablet og batteriet",
        'selftest_flash': "Blitzen affyrede ikke - kontroller blitz, udløser og standby",
        'selftest_capture': "Testbillede mislykkedes - kontroller kameraet",
        'selftest_printer': "Ingen printer fundet - kontroller USB-kablet og strømmen",
        'selftest_printer_error': "Printeren melder: {}",
        'selftest_paper': "Kun {} udskrifter tilbage i kassetten",
        'selftest_disk': "Disken er næsten fuld: {} GB tilbage",
        'selftest_clock': "Forkert ur: {}",
        'intro': "Tag et foto",
        'intro_print': 'Eller du kan\nstadig udskrive\ndette foto',
        'choose': "Vælg dit layout",
        '1': "1 Foto",
        '2': "2 Fotos",
        '3': "3 Fotos",
        '4': "4 Fotos",
        'chosen': "Gør dig klar!",
        'start': "Kom så!",
        'another': "Én til?",
        'another_yes': "Ja!",
        'another_no': "Færdig",
        'smile': "Smil !",
        'processing': "Fremkalder Foto...",
        'print': "Print foto?",
        'print_forget': "Venligst\nglem dette\nfoto",
        'finished': "Tak",
        'qrcode': "Dine billeder.\nPå mobilen.",
        'qrcode_hint': "Peg mobilkameraet mod koden",
        'oops': "Ups! Noget gik galt",
        'pin': "Indtast PIN",
        'pin_wrong': "Forkert PIN",
    },
    'en': {
        'delete_button': "Oops, delete",
        'delete_confirm': "Delete this picture?",
        'delete_yes': "Yes, delete it",
        'delete_no': "No, keep it",
        'deleted': "Gone!",
        'selftest_ok': "All set!",
        'selftest_problems': "Please check:",
        'selftest_camera': "No camera found - check the USB cable and the battery",
        'selftest_flash': "The flash did not fire - check the flash, the trigger and the standby",
        'selftest_capture': "Test capture failed - check the camera",
        'selftest_printer': "No printer found - check the USB cable and the power",
        'selftest_printer_error': "Printer reports: {}",
        'selftest_paper': "Only {} prints left in the cassette",
        'selftest_disk': "Disk almost full: {} GB left",
        'selftest_clock': "Wrong clock: {}",
        'intro': "Smile, you're on!|Photo time!|Ready?",
        'intro_print': "Or you can\nstill print\nthis photo",
        'choose': "Choose your layout",
        '1': "1 photo",
        '2': "2 photos",
        '3': "3 photos",
        '4': "4 photos",
        'chosen': "Let's go!",
        'start': "Press me|Let's go!|Strike a pose!",
        'another': "Another one?|One more?|Encore?",
        'another_yes': "Sure!",
        'another_no': "Done",
        'smile': "Smile !|Cheese!|Say cheese!",
        'processing': "Processing...|One moment...|Almost done...",
        'print': "Print the photo?",
        'print_forget': "Please\nforget this\nphoto",
        'finished': "Thanks|Thank you!|You rock!",
        'qrcode': "Your pictures.\nOn your phone.",
        'qrcode_hint': "Point your phone camera at the code, no Wi-Fi needed",
        'oops': "Oops something went wrong",
        'pin': "Enter the PIN",
        'pin_wrong': "Wrong PIN",
    },
    'es': {
        'delete_button': "Uy, borrar",
        'delete_confirm': "¿Borrar esta foto?",
        'delete_yes': "Sí, borrar",
        'delete_no': "No, guardar",
        'deleted': "¡Borrada!",
        'selftest_ok': "¡Todo listo!",
        'selftest_problems': "Compruebe:",
        'selftest_camera': "No se encontró ninguna cámara - compruebe el cable USB y la batería",
        'selftest_flash': "El flash no se disparó - compruebe el flash, el disparador y el modo de espera",
        'selftest_capture': "La foto de prueba falló - compruebe la cámara",
        'selftest_printer': "No se encontró ninguna impresora - compruebe el cable USB y la alimentación",
        'selftest_printer_error': "La impresora indica: {}",
        'selftest_paper': "Solo quedan {} impresiones en el cartucho",
        'selftest_disk': "Disco casi lleno: quedan {} GB",
        'selftest_clock': "Reloj incorrecto: {}",
        'intro': "Sacate Una Foto",
        'intro_print': "O Puedes\nTodavia Imprimir\nEsta Foto",
        'choose': "Elige el tipo de foto",
        '1': "1 Foto",
        '2': "2 Fotos",
        '3': "3 Fotos",
        '4': "4 Fotos",
        'chosen': "Adelante!!",
        'start': "¡Vamos!",
        'another': "¿Otra más?",
        'another_yes': "¡Sí!",
        'another_no': "Listo",
        'smile': "Sonríe!!",
        'processing': "Procesando...",
        'print': "¿Imprimir esta foto?",
        'print_forget': "Por favor\nolvida\nesta foto",
        'finished': "Gracias",
        'qrcode': "Tus fotos.\nEn tu móvil.",
        'qrcode_hint': "Apunta la cámara del móvil al código",
        'oops': "Maldición! Algo salió mal",
        'pin': "Introduce el PIN",
        'pin_wrong': "PIN incorrecto",
    },
    'fr': {
        'delete_button': "Oups, supprimer",
        'delete_confirm': "Supprimer cette photo ?",
        'delete_yes': "Oui, supprimer",
        'delete_no': "Non, garder",
        'deleted': "C'est supprimé !",
        'selftest_ok': "Tout est prêt !",
        'selftest_problems': "À vérifier :",
        'selftest_camera': "Aucun appareil photo trouvé - vérifiez le câble USB et la batterie",
        'selftest_flash': "Le flash ne s'est pas déclenché - vérifiez le flash, le déclencheur et la veille",
        'selftest_capture': "Photo de test échouée - vérifiez l'appareil photo",
        'selftest_printer': "Aucune imprimante trouvée - vérifiez le câble USB et l'alimentation",
        'selftest_printer_error': "L'imprimante indique : {}",
        'selftest_paper': "Plus que {} impressions dans la cassette",
        'selftest_disk': "Disque presque plein : {} Go restants",
        'selftest_clock': "Horloge incorrecte : {}",
        'intro': "Faire une photo",
        'intro_print': "Ou sinon\ntu peux toujours\nimprimer\ncette photo",
        'choose': "Choisis ton format",
        '1': "1 photo",
        '2': "2 photos",
        '3': "3 photos",
        '4': "4 photos",
        'chosen': "C'est parti !",
        'start': "C'est parti !",
        'another': "Une autre ?",
        'another_yes': "Oui !",
        'another_no': "Terminé",
        'smile': "Souriez !",
        'processing': "Préparation du montage",
        'print': "Imprimer la photo ?",
        'print_forget': "Oublie\ncette photo\ns'il te plait",
        'finished': "Merci",
        'qrcode': "Tes photos.\nSur ton téléphone.",
        'qrcode_hint': "Vise le code avec l'appareil photo du téléphone",
        'oops': "Oups quelque chose s'est mal passé",
        'pin': "Entrez le code",
        'pin_wrong': "Code incorrect",
    },
    'hu': {
        'delete_button': "Hoppá, törlés",
        'delete_confirm': "Töröljük ezt a képet?",
        'delete_yes': "Igen, törlés",
        'delete_no': "Nem, marad",
        'deleted': "Törölve!",
        'selftest_ok': "Minden kész!",
        'selftest_problems': "Ellenőrizze:",
        'selftest_camera': "Nem található kamera - ellenőrizze az USB-kábelt és az akkumulátort",
        'selftest_flash': "A vaku nem villant - ellenőrizze a vakut, a kioldót és a készenlétet",
        'selftest_capture': "A tesztfotó nem sikerült - ellenőrizze a kamerát",
        'selftest_printer': "Nem található nyomtató - ellenőrizze az USB-kábelt és a tápellátást",
        'selftest_printer_error': "A nyomtató jelzi: {}",
        'selftest_paper': "Már csak {} nyomat van a kazettában",
        'selftest_disk': "A lemez majdnem megtelt: {} GB szabad",
        'selftest_clock': "Hibás óra: {}",
        'intro': "Akarsz egy képet",
        'intro_print': 'Vagy\nkinyomtathatja\nezt a fényképet',
        'choose': "Kérlek válassz",
        '1': "1 kép",
        '2': "2 kép",
        '3': "3 kép",
        '4': "4 kép",
        'chosen': "Készülj!",
        'start': "Gyerünk!",
        'another': "Még egyet?",
        'another_yes': "Igen!",
        'another_no': "Kész",
        'smile': "Csiizzz!",
        'processing': "Feldolgozás...",
        'print': "Nyomtatod a képet?",
        'print_forget': "Kérjük,\nfelejtsd el ezt\na képet",
        'finished': "Köszi",
        'qrcode': "A képeid.\nA telefonodon.",
        'qrcode_hint': "Irányítsd a telefon kameráját a kódra",
        'oops': "Sajnos valami hiba történt",
        'pin': "Add meg a PIN-t",
        'pin_wrong': "Hibás PIN",
    },
    'it': {
        'delete_button': "Ops, elimina",
        'delete_confirm': "Eliminare questa foto?",
        'delete_yes': "Sì, elimina",
        'delete_no': "No, tienila",
        'deleted': "Eliminata!",
        'selftest_ok': "Tutto pronto!",
        'selftest_problems': "Controllare:",
        'selftest_camera': "Nessuna fotocamera trovata - controllare il cavo USB e la batteria",
        'selftest_flash': "Il flash non è scattato - controllare il flash, il trigger e lo standby",
        'selftest_capture': "Foto di prova non riuscita - controllare la fotocamera",
        'selftest_printer': "Nessuna stampante trovata - controllare il cavo USB e l'alimentazione",
        'selftest_printer_error': "La stampante segnala: {}",
        'selftest_paper': "Solo {} stampe rimaste nella cassetta",
        'selftest_disk': "Disco quasi pieno: {} GB liberi",
        'selftest_clock': "Orologio errato: {}",
        'intro': "Scatta una foto",
        'intro_print': 'Oppure puoi\nstampare\nquesta foto',
        'choose': "Scegli il formato",
        '1': "1 foto",
        '2': "2 foto",
        '3': "3 foto",
        '4': "4 foto",
        'chosen': "Andiamo!",
        'start': "Si parte!",
        'another': "Un'altra?",
        'another_yes': "Sì!",
        'another_no': "Fatto",
        'smile': "Sorridi!",
        'processing': "Elaborazione...",
        'print': "Stampo la foto?",
        'print_forget': "Per favore\nignora questa\nfoto",
        'finished': "Grazie",
        'qrcode': "Le tue foto.\nSul telefono.",
        'qrcode_hint': "Inquadra il codice con la fotocamera",
        'oops': "Oops qualcosa è andato storto",
        'pin': "Inserisci il PIN",
        'pin_wrong': "PIN errato",
    },
    'nl': {
        'delete_button': "Oeps, wissen",
        'delete_confirm': "Deze foto wissen?",
        'delete_yes': "Ja, wissen",
        'delete_no': "Nee, houden",
        'deleted': "Gewist!",
        'selftest_ok': "Alles klaar!",
        'selftest_problems': "Controleer:",
        'selftest_camera': "Geen camera gevonden - controleer de USB-kabel en de accu",
        'selftest_flash': "De flitser is niet afgegaan - controleer flitser, trigger en stand-by",
        'selftest_capture': "Testfoto mislukt - controleer de camera",
        'selftest_printer': "Geen printer gevonden - controleer de USB-kabel en de stroom",
        'selftest_printer_error': "De printer meldt: {}",
        'selftest_paper': "Nog maar {} afdrukken in de cassette",
        'selftest_disk': "Schijf bijna vol: nog {} GB vrij",
        'selftest_clock': "Verkeerde klok: {}",
        'intro': "Neem een foto",
        'intro_print': "Of je kan\nnog altijd \ndeze foto printen",
        'choose': "Kies een ontwerp",
        '1': "1 foto",
        '2': "2 foto’s",
        '3': "3 foto’s",
        '4': "4 foto’s",
        'chosen': "We gaan ervoor!",
        'start': "Druk hier!",
        'another': "Nog eentje?",
        'another_yes': "Ja!",
        'another_no': "Klaar",
        'smile': "Lachen!",
        'processing': "Verwerken...",
        'print': "Print de foto?",
        'print_forget': "Vergeet\ndeze foto\nalstublieft",
        'finished': "Bedankt",
        'qrcode': "Jouw foto's.\nOp je telefoon.",
        'qrcode_hint': "Richt je telefooncamera op de code",
        'oops': "Oeps er ging iets mis",
        'pin': "Voer de pincode in",
        'pin_wrong': "Onjuiste pincode",
    },
    'no': {
        'delete_button': "Oi, slett",
        'delete_confirm': "Slette dette bildet?",
        'delete_yes': "Ja, slett det",
        'delete_no': "Nei, behold det",
        'deleted': "Slettet!",
        'selftest_ok': "Alt klart!",
        'selftest_problems': "Vennligst sjekk:",
        'selftest_camera': "Fant ikke noe kamera - sjekk USB-kabelen og batteriet",
        'selftest_flash': "Blitsen gikk ikke av - sjekk blits, utløser og hvilemodus",
        'selftest_capture': "Testbilde mislyktes - sjekk kameraet",
        'selftest_printer': "Fant ingen skriver - sjekk USB-kabelen og strømmen",
        'selftest_printer_error': "Skriveren melder: {}",
        'selftest_paper': "Bare {} utskrifter igjen i kassetten",
        'selftest_disk': "Disken er nesten full: {} GB igjen",
        'selftest_clock': "Feil klokke: {}",
        'intro': "Ta et bilde",
        'intro_print': 'Eller du kan\nfremdeles printe\ndette bildet',
        'choose': "Velg ditt utseende",
        '1': "1 bilde",
        '2': "2 bilder",
        '3': "3 bilder",
        '4': "4 bilder",
        'chosen': "Start!",
        'start': "Kjør!",
        'another': "Én til?",
        'another_yes': "Ja!",
        'another_no': "Ferdig",
        'smile': "Smil !",
        'processing': "Behandler...",
        'print': "Printe bildet?",
        'print_forget': "Glem\ndette\nbildet",
        'finished': "Takk",
        'qrcode': "Bildene dine.\nPå mobilen.",
        'qrcode_hint': "Rett mobilkameraet mot koden",
        'oops': "Ops, noe gikk galt",
        'pin': "Skriv inn PIN",
        'pin_wrong': "Feil PIN",
    },
    'pt': {
        'delete_button': "Ups, apagar",
        'delete_confirm': "Apagar esta foto?",
        'delete_yes': "Sim, apagar",
        'delete_no': "Não, manter",
        'deleted': "Apagada!",
        'selftest_ok': "Tudo pronto!",
        'selftest_problems': "Verifique:",
        'selftest_camera': "Nenhuma câmara encontrada - verifique o cabo USB e a bateria",
        'selftest_flash': "O flash não disparou - verifique o flash, o disparador e o modo de espera",
        'selftest_capture': "Foto de teste falhou - verifique a câmara",
        'selftest_printer': "Nenhuma impressora encontrada - verifique o cabo USB e a energia",
        'selftest_printer_error': "A impressora indica: {}",
        'selftest_paper': "Restam apenas {} impressões na cassete",
        'selftest_disk': "Disco quase cheio: restam {} GB",
        'selftest_clock': "Relógio errado: {}",
        'intro': "Tira uma foto",
        'intro_print': 'Ainda podes\nimprimir esta\nfoto',
        'choose': "Escolhe o teu formato",
        '1': "1 foto",
        '2': "2 fotos",
        '3': "3 fotos",
        '4': "4 fotos",
        'chosen': "Vamos!",
        'start': "Vamos!",
        'another': "Mais uma?",
        'another_yes': "Sim!",
        'another_no': "Pronto",
        'smile': "Sorri!",
        'processing': "A processar...",
        'print': "Imprimir foto?",
        'print_forget': "Por favor\nesqueçe-te\ndesta foto",
        'finished': "Obrigado!",
        'qrcode': "As tuas fotos.\nNo telemóvel.",
        'qrcode_hint': "Aponta a câmara do telemóvel ao código",
        'oops': "Oops, ocorreu um erro.",
        'pin': "Introduza o PIN",
        'pin_wrong': "PIN incorreto",
    },
    'se': {
        'delete_button': "Hoppsan, radera",
        'delete_confirm': "Radera den här bilden?",
        'delete_yes': "Ja, radera",
        'delete_no': "Nej, behåll",
        'deleted': "Raderad!",
        'selftest_ok': "Allt klart!",
        'selftest_problems': "Kontrollera:",
        'selftest_camera': "Ingen kamera hittades - kontrollera USB-kabeln och batteriet",
        'selftest_flash': "Blixten utlöstes inte - kontrollera blixt, utlösare och viloläge",
        'selftest_capture': "Testbild misslyckades - kontrollera kameran",
        'selftest_printer': "Ingen skrivare hittades - kontrollera USB-kabeln och strömmen",
        'selftest_printer_error': "Skrivaren meddelar: {}",
        'selftest_paper': "Bara {} utskrifter kvar i kassetten",
        'selftest_disk': "Disken är nästan full: {} GB kvar",
        'selftest_clock': "Fel klocka: {}",
        'intro': "Ta en bild",
        'intro_print': 'Eller så kan du\nfortfarande\nskriva ut den här bilden',
        'choose': "Välj layout",
        '1': "1 bild",
        '2': "2 bilder",
        '3': "3 bilder",
        '4': "4 bilder",
        'chosen': "Kör!",
        'start': "Kör!",
        'another': "En till?",
        'another_yes': "Ja!",
        'another_no': "Klar",
        'smile': "Smile!",
        'processing': "Jobbar...",
        'print': "Skriv ut bilden!",
        'print_forget': "Glöm\nden här\nbilden",
        'finished': "Tack",
        'qrcode': "Dina bilder.\nI mobilen.",
        'qrcode_hint': "Rikta mobilkameran mot koden",
        'oops': "Oops, nånting blev fel",
        'pin': "Ange PIN",
        'pin_wrong': "Fel PIN",
    },
}


def init(filename, clear=False):
    """Initialize the translation system.

    :param filename: path to the translations file
    :type filename: str
    :param clear: restore default translations
    :type clear: bool
    """
    PARSER.filename = osp.abspath(osp.expanduser(filename))

    if not osp.isfile(PARSER.filename) or clear:
        LOGGER.info("Generate the translation file in '%s'", PARSER.filename)
        dirname = osp.dirname(PARSER.filename)
        if not osp.isdir(dirname):
            os.makedirs(dirname)

        with io.open(PARSER.filename, 'w', encoding="utf-8") as fp:
            for section, options in DEFAULT.items():
                fp.write("[{}]\n".format(section))
                for name, value in options.items():
                    value = value.splitlines()
                    fp.write("{} = {}\n".format(name, value[0]))
                    if len(value) > 1:
                        for part in value[1:]:
                            fp.write("    {}\n".format(part))
                fp.write("\n\n")

    PARSER.read(PARSER.filename, encoding='utf-8')

    # Update the current file with missing language(s) and key(s)
    changed = False
    for section, options in DEFAULT.items():
        if not PARSER.has_section(section):
            changed = True
            LOGGER.debug("Add [%s] to available language list", section)
            PARSER.add_section(section)

        for option, value in options.items():
            if not PARSER.has_option(section, option):
                changed = True
                LOGGER.debug("Add [%s][%s] to available translations", section, option)
                PARSER.set(section, option, value)

    if changed:
        with io.open(PARSER.filename, 'w', encoding="utf-8") as fp:
            PARSER.write(fp)


def edit():
    """Open a text editor to edit the translations.
    """
    if not getattr(PARSER, 'filename', None):
        raise EnvironmentError("Translation system is not initialized")

    open_text_editor(PARSER.filename)


def get_supported_languages():
    """Return the list of supported language.
    """
    if getattr(PARSER, 'filename', None):
        return list(sorted(lang for lang in PARSER.sections()))
    return list(sorted(DEFAULT.keys()))


def pick_variant(text):
    """Return one of the variants of a text, chosen at random. The variants
    are separated by ``|`` (``"Smile!|Cheese!"``), so that the guests do not
    always read the same words.

    :param text: text holding one or several variants
    :type text: str
    """
    variants = [variant.strip() for variant in text.split(VARIANTS_SEPARATOR)]
    variants = [variant for variant in variants if variant]
    if not variants:
        return text
    return random.choice(variants)


def get_translated_text(key):
    """Return the text corresponding to the key in the language defined in the config.

    :param key: key in the translation file
    :type key: str
    """
    if not getattr(PARSER, 'filename', None):
        raise EnvironmentError("Translation system is not initialized")

    if PARSER.has_section(CURRENT) and PARSER.has_option(CURRENT, key):
        return pick_variant(PARSER.get(CURRENT, key).strip('"'))
    elif PARSER.has_option('en', key):
        LOGGER.warning("Unsupported language '%s', fallback to English", CURRENT)
        return pick_variant(PARSER.get('en', key).strip('"'))

    LOGGER.debug("No translation defined for '%s/%s' key", CURRENT, key)
    return None
