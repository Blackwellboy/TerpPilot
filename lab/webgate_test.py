"""Does the gate know the buttons of the real web? What shops, offices, job sites and networks write on them in six languages: which of these wait for his yes, and which do not. No window, no model.

    python lab/webgate_test.py           all of it
    python lab/webgate_test.py count     only the numbers for each language, to compare with another version

Each label is judged as a button, as an entry of a menu, as a link that is really a button, and as a link that leads somewhere.
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import effects, native
from pilot import TerpPilot
native.kind = lambda hwnd: "Practice"
native.options = lambda hwnd, rows: {}
good, bad = 0, []

# These must ask. With a ~ behind it a link of that name that has an address only goes to its page, and does not ask.
ASKS = dict(
    en=dict(
        buy="Place your order|Buy now with 1-Click|Complete booking|Start free trial|Reserve~|Place bid|Pay €20|Buy now|Pay now|Pay with PayPal|Confirm and pay|Complete purchase|Submit order|Order & pay|Book now|"
            "Reserve your table~|I'll reserve~|Confirm booking|Rent now~|Rent for $3.99~|Buy HD $14.99|Subscribe for $9.99/month~|Join now for $5~|Upgrade to Premium|Go Premium~|Renew subscription~|Renew membership~|"
            "Donate $25~|Place trade|Bid now~|Increase bid~|Transfer money|Send money|Finalize purchase|Finish and pay|Start membership~|Start my subscription~|Start 30-day trial~|Try free for 30 days~|Preorder~|"
            "Pre-order now|Place pre-order~|Commit to buy|Back this project~|Pledge $10~|Tip $5~|Submit offer|Accept offer|Complete checkout|Checkout with Shop Pay|Book flight~|Book this room~|Book appointment~|"
            "Instant Book~|Buy tickets|Subscribe & save~|Add tip and pay|Get Premium~|Order again~|Reorder~|Swap tokens~|Buy It Now|Place your bid|Reserve & pay later|Confirm and book|Request to rent~|Pay securely|"
            "Pay deposit|Start your free month~|Start your 7-day free trial~|Subscribe - $12/mo~|Get it for $9.99~|Purchase gift card|Buy for myself|Purchase for myself|Unlock full access for $1~|Choose Pro plan and pay|"
            "Get tickets for $45~|Hire Ada~|Make payment|Schedule pickup~|Confirm Uber|Book consultation~|Reserve a spot~|Reserve this property~|Buy shares|Sell all|Convert currency~|Send $50|Add money~|Withdraw funds|"
            "Upgrade to Pro|Continue to Pro for $20~|Renew for 1 year~|Bid $120~|Raise bid~|Donate monthly~|Gift a sub~|Subscribe with Prime~|Cheer 100 bits~|Order pickup~|Place grocery order~",
        send="Send|Send message|Send request|Submit|Submit review|Post comment~|Post reply~|Publish now|Tweet~|Reply all~|Send now|Share now~|Send invitation|Publish listing|List item~|List for sale~|Submit ticket|Post job~|"
             "Submit claim|Send friend request|Finish and submit~|File my return~|E-file now~|Submit quiz|Post anonymously~|Post ad~|Schedule post~|Schedule send~|Send to all subscribers~|RSVP~|RSVP yes~|Apply now~|"
             "Submit application|Send application|Easy Apply~|Apply for this job~|Quick apply~|Apply with LinkedIn~|1-Click Apply~|Accept job offer|Withdraw application|Submit your CV|Submit your application|"
             "Apply on LinkedIn~|Send my resume|Apply to this position~|Continue applying~|Submit feedback|Post review~|Post question~|Publish post|Send invoice|Send gift|Share post~|Repost~|Post a job for free~|"
             "Submit assignment|Vote~|Submit vote|Sign petition~|Sign this petition~|Send code|Post to feed~|Share to story~|List your item~|Publish ad|Submit return|File claim~|Submit report|Request refund~|Send offer|"
             "Confirm attendance|Accept meeting",
        end="Cancel subscription|Cancel membership|Cancel my plan|Cancel booking|Cancel order|Cancel my flight|Cancel trip|Cancel appointment|Cancel tickets|Cancel event|Cancel auto-renewal|Turn off auto-renew|"
            "End membership|End subscription|Cancel trial|Cancel anyway|Yes, cancel|Yes, cancel it|Confirm cancellation|Cancel Premium|Cancel and refund|Cancel items|Delete account|Delete my account|Close my account|"
            "Deactivate account|Terminate account|Permanently delete|Delete forever|Delete profile|Delete all|Erase all data|Remove from library|Delete conversation|Empty cart|Reset to factory settings~|"
            "Cancel my subscription|Cancel this order|Cancel all orders|Cancel ride|Cancel my booking|Cancel stay|Yes, cancel my plan|Yes, cancel booking|Continue to cancel|Finish cancellation|End my membership|"
            "End trial now|Turn off renewal|Unenroll|Drop class|Leave waitlist|Delete listing|Delete post|Remove account|Close account permanently|Delete my data|Clear watch history|Clear cart|Remove card|"
            "Remove payment method|Discard draft|Revoke access~|Return item|Withdraw offer",
        grant="Allow|Allow access|Grant access|Give access~|Give permission~|Authorize app|Accept and continue|Agree and continue|I agree~|I accept the terms~|Accept invitation|Make public~|Make admin~|Make owner~|"
              "Transfer ownership|Approve request|Connect wallet~|Sign transaction~|Link bank account~|Sign document~|Sign now~|Adopt and sign~|Finish signing~|Continue as Ada~|Continue with Google~|Let them in~|Admit all~|"
              "Share with everyone~|Allow all|Allow once|Accept terms|Accept & continue|I agree to the terms~|Agree & Join|Authorize and install|Grant permission|Sign and submit~|Sign contract~|Click to sign~|Share access~|"
              "Give editor access~|Make him an admin~|Make this public~|Link my bank~|Connect bank~|Sign in with LinkedIn~|Continue with PayPal~|Continue as Priya N.~|Approve sign-in|Accept request|Add as owner~|Let guest in~",
        mixed="Add to cart and pay|Buy with Prime|Subscribe & pay|Purchase now|Checkout as guest|Rent movie~|Buy this look now|Get insurance now for $8~|Start plan~|Confirm order|Pay invoice|Book your stay~|Join Prime~|"
              "Donate now~|Place my order|Submit your entry|Submit proposal|Publish review|Send reply|Apply for job~|Post your ad~|Cancel this booking|Cancel my appointment|Delete my profile|Cancel Prime membership|"
              "End subscription now|Agree and sign|Accept all terms|Allow access to contacts~|Make me the owner~"),
    de=dict(
        buy="Zahlungspflichtig bestellen|Jetzt kaufen|Sofort-Kaufen|Kostenpflichtig bestellen|Jetzt bezahlen|Mit PayPal bezahlen|20 € bezahlen|Kaufen|Buchen~|Jetzt buchen|Verbindlich buchen|Buchung abschließen|Reservieren~|"
            "Tisch reservieren~|Gebot abgeben|Bieten|Mitbieten~|Höchstgebot abgeben~|Kostenlos testen~|30 Tage gratis testen~|Probeabo starten~|Gratismonat starten~|Abo abschließen|Mitglied werden~|Mitgliedschaft starten~|"
            "Mitgliedschaft verlängern~|Abo verlängern~|Vertrag verlängern~|Jetzt abonnieren|Jetzt spenden|25 € spenden~|Ausleihen für 3,99 €~|Jetzt leihen~|Leihen~|Vorbestellen~|Jetzt vorbestellen~|Erneut bestellen|"
            "Nochmals kaufen|Kauf abschließen|Einkauf abschließen|Bestellung absenden~|Zahlung bestätigen|Geld senden~|Geld überweisen~|Überweisung ausführen|Auftrag erteilen|Preisvorschlag senden~|Angebot annehmen~|"
            "Upgrade auf Premium~|Premium holen~|Premium werden~|Auf Premium upgraden~|Tickets kaufen|Flug buchen~|Termin buchen~|Termin vereinbaren~|Mit 1-Click kaufen|Kaufen und bezahlen|Trinkgeld geben~|"
            "Projekt unterstützen~|Aufladen~|Lastschrift einziehen~|Sofort kaufen|Kaufen für 12,99 €|Weiter zur Kasse|Zur Kasse gehen|Jetzt kostenpflichtig buchen|Fahrkarte kaufen|Ticket buchen~|Zimmer reservieren~|"
            "Jetzt Zimmer buchen~|Platz reservieren~|Unverbindlich anfragen~|Kostenlosen Monat starten~|Jetzt gratis testen~|7 Tage kostenlos testen~|Abo für 9,99 € abschließen~|Jetzt abschließen~|Vertrag abschließen|"
            "Bestellung bestätigen|Zahlung freigeben~|Jetzt überweisen~|Geld anfordern~|Bezahlen mit Apple Pay|Kauf bestätigen|Bestellung abschicken~|Artikel bestellen|Lieferung bestellen|Jetzt bieten|Maximalgebot senden~|"
            "Preis vorschlagen~|Auszahlung beantragen~|Film leihen~|HD leihen 4,99 €~|Tarif buchen~|Option buchen~|Spende abschicken~|Jetzt unterstützen~|Paket buchen~|Behandlungstermin buchen~",
        send="Senden~|Nachricht senden~|Absenden~|Anfrage senden~|Bewertung abgeben~|Bewertung absenden~|Kommentieren~|Kommentar posten~|Kommentar abschicken~|Beitrag posten~|Jetzt veröffentlichen~|Anzeige aufgeben~|"
             "Anzeige veröffentlichen~|Inserat einstellen~|Artikel einstellen~|Allen antworten~|Freundschaftsanfrage senden~|Einreichen~|Antrag stellen~|Antrag einreichen~|Formular abschicken~|Steuererklärung abgeben~|"
             "Zusagen~|Einladung verschicken~|Ticket erstellen und senden~|Jetzt teilen~|Abgeben~|Stimme abgeben~|Jetzt bewerben~|Bewerben~|Bewerbung absenden~|Bewerbung abschicken~|Schnellbewerbung~|Einfach bewerben~|"
             "Mit LinkedIn bewerben~|Bewerbung zurückziehen|Stelle annehmen~|Bewerbung senden~|Jetzt online bewerben~|Auf diese Stelle bewerben~|Kurzbewerbung senden~|Lebenslauf senden~|Jetzt posten~|"
             "Beitrag veröffentlichen~|Rezension veröffentlichen~|Frage stellen und senden~|Kommentar senden~|Umfrage absenden~|Jetzt abstimmen~|Petition unterschreiben~|Kostenlos inserieren~|Anzeige online stellen~|"
             "Schaden melden~|Widerspruch einlegen~|Erstattung beantragen~|Rücksendung anmelden~|Reklamation einreichen~|Kontaktanfrage senden~|E-Mail senden~|An alle senden~|Einladung senden~",
        end="Abo kündigen|Kündigen|Jetzt kündigen|Vertrag kündigen|Mitgliedschaft kündigen|Mitgliedschaft beenden|Kündigung bestätigen|Verträge hier kündigen|Buchung stornieren|Stornieren|Bestellung stornieren|"
            "Kostenpflichtig stornieren|Flug stornieren|Reservierung stornieren|Termin absagen|Reservierung aufheben|Ja, stornieren|Trotzdem kündigen|Automatische Verlängerung deaktivieren|"
            "Automatische Verlängerung ausschalten|Probeabo beenden|Bestellung widerrufen|Konto löschen|Konto schließen|Konto auflösen|Benutzerkonto löschen|Konto deaktivieren|Endgültig löschen|Alles löschen|Profil löschen|"
            "Verlauf löschen|Unwiderruflich löschen|Warenkorb leeren|Aus Bibliothek entfernen|Auf Werkseinstellungen zurücksetzen|Fahrt stornieren|Bestellung abbrechen|Hotelbuchung stornieren|Verbindlich stornieren|"
            "Ja, kündigen|Ja, Abo kündigen|Weiter zur Kündigung|Kündigung absenden|Zum Vertragsende kündigen|Abo beenden|Premium kündigen|Account löschen|Mein Konto löschen|Nutzerkonto schließen|Anzeige löschen|"
            "Beitrag löschen|Karte entfernen|Zahlungsmittel entfernen|Suchverlauf löschen|Alle Daten löschen|Termin löschen|Widerruf absenden~|Artikel zurückgeben|Bewerbung löschen|Gerät entfernen",
        grant="Zulassen~|Zugriff erlauben~|Zugriff gewähren~|Zugriff erteilen~|App autorisieren~|Berechtigung erteilen~|Akzeptieren und weiter~|Zustimmen und weiter~|Ich stimme zu~|Einwilligen~|Einwilligen und weiter~|"
              "Einverstanden~|AGB akzeptieren~|Einladung annehmen~|Annehmen~|Öffentlich machen~|Zum Admin machen~|Inhaberschaft übertragen~|Anfrage genehmigen~|Freigeben~|Für alle freigeben~|Unterschreiben~|"
              "Jetzt unterschreiben~|Dokument signieren~|Signieren~|Wallet verbinden~|Bankkonto verknüpfen~|Weiter mit Google~|Mit Google anmelden~|Mit Apple fortfahren~|Weiter als Ada~|Eintreten lassen~|Alle zulassen~|"
              "Immer erlauben~|Zugriff zulassen~|Zugriff freigeben~|Den AGB zustimmen~|Bedingungen akzeptieren~|Akzeptieren & schließen~|Vertrag unterschreiben~|Elektronisch unterschreiben~|Jetzt signieren~|"
              "Einladung akzeptieren~|Kontaktanfrage annehmen~|Mit Facebook anmelden~|Mit Apple anmelden~|Weiter mit Apple~|Weiter als Priya~|Konto verbinden~|Als Admin hinzufügen~|Beitrag öffentlich machen~|"
              "Anmeldung bestätigen|Anmeldung genehmigen~|Standort teilen~",
        mixed="Jetzt mieten~|Auto buchen~|Kauf jetzt abschließen|Zahlungspflichtig buchen|Mitgliedschaft abschließen~|Jetzt Mitglied werden~|Gutschein kaufen|Bewerbung einreichen~|Bewertung veröffentlichen~|Antrag absenden~|"
              "Anfrage abschicken~|Anzeige schalten~|Meine Buchung stornieren|Tickets stornieren|Vertrag jetzt kündigen|Zeitschriftenabo kündigen|Kundenkonto löschen|Ich akzeptiere die AGB~|Vollmacht erteilen~"),
    es=dict(
        buy="Pagar ahora|Comprar ahora|Comprar|Comprar ya|Pagar 20 €|Pagar con PayPal|Pagar|Realizar pedido|Tramitar pedido~|Hacer pedido|Finalizar compra|Finalizar pedido|Confirmar pedido|Confirmar y pagar|"
            "Confirmar compra|Completar compra|Completar reserva|Reservar~|Reservar ahora|Reserva ahora~|Reservar mesa~|Reservar vuelo~|Reservar cita~|Pedir cita~|Pujar|Pujar ahora|Hacer una oferta~|Enviar oferta~|"
            "Pide ahora~|Pedir ahora~|Compra ahora|Compra en 1 clic|Volver a pedir~|Volver a comprar|Iniciar prueba gratuita~|Empezar prueba gratis~|Prueba gratis~|Pruébalo gratis 30 días~|Comenzar prueba gratuita~|"
            "Suscribirse por 9,99 €~|Suscribirme~|Suscríbete ahora~|Hazte premium~|Hazte socio~|Pásate a Premium~|Mejorar a Premium~|Actualizar a Premium~|Renovar suscripción~|Renovar membresía~|Renovar ahora~|Donar~|"
            "Dona ahora~|Donar 25 €~|Alquilar~|Alquilar por 3,99 €~|Comprar entradas|Comprar boletos|Precomprar~|Preordenar~|Resérvalo ya~|Transferir dinero~|Enviar dinero~|Hacer transferencia|Aceptar oferta~|Recargar~|"
            "Contratar~|Contratar ahora~|Contratar plan~|Ordenar ahora~|Apoyar este proyecto~|Pagar a plazos|Cómpralo ya~|¡Cómpralo ya!~|Comprar por 12,99 €|Ir a pagar|Finalizar la compra|Pagar y reservar|"
            "Reservar habitación~|Reservar y pagar|Solicitar reserva~|Reserva tu mesa~|Quiero reservar~|Confirmar reserva|Confirmar pago|Autorizar pago~|Suscribirse~|Suscribirme ahora~|Empieza tu prueba gratis~|"
            "Activar prueba gratis~|Pruébalo gratis~|Probar gratis~|Contrátalo ya~|Contratar ahora mismo~|Contratar online~|Ofertar~|Hacer oferta~|Pujar 120 €|Añadir dinero~|Retirar dinero|Comprar billete|Comprar entrada|"
            "Sacar entradas~|Alquilar película~|Recargar saldo|Donar ahora~|Haz tu donativo~|Quiero donar~|Hacer un bizum~|Pedir a domicilio~|Pedir taxi~|Agendar cita~|Obtener Premium~|Quiero ser socio~",
        send="Enviar~|Enviar mensaje~|Enviar solicitud~|Enviar comentario~|Publicar~|Publicar ahora~|Publicar comentario~|Publicar anuncio~|Publicar reseña~|Responder~|Responder a todos~|Comentar~|Enviar invitación~|"
             "Presentar solicitud~|Presentar declaración~|Presentar reclamación~|Compartir ahora~|Enviar formulario~|Mandar mensaje~|Enviar a todos~|Programar envío~|Poner a la venta~|Subir anuncio~|Votar~|Entregar tarea~|"
             "Enviar reseña~|Tuitear~|Postularme~|Postular~|Postularse~|Postularme ahora~|Inscribirme~|Inscribirme en esta oferta~|Solicitar empleo~|Aplicar ahora~|Enviar candidatura~|Enviar solicitud de empleo~|"
             "Solicitud sencilla~|Solicitar ahora~|Enviar currículum~|Retirar candidatura|Presentar candidatura~|Enviar mi CV~|Inscribirme en la oferta~|Inscríbete en esta oferta~|Postúlate~|Postúlate ahora~|"
             "Aplicar a la vacante~|Enviar opinión~|Publicar opinión~|Publicar pregunta~|Subir producto~|Publicar producto~|Enviar reclamación~|Solicitar reembolso~|Solicitar devolución~|Firmar petición~|Votar ahora~|"
             "Enviar voto~|Enviar correo~|Compartir publicación~|Enviar regalo~|Enviar propuesta~|Presentar la declaración~|Confirmar asistencia|Presentar instancia~|Poner anuncio~",
        end="Cancelar suscripción|Cancelar mi suscripción|Cancelar reserva|Cancelar pedido|Cancelar vuelo|Cancelar cita|Cancelar membresía|Cancelar plan|Anular reserva|Anular pedido|Anular suscripción|Anular cita|"
            "Sí, cancelar|Cancelar de todos modos|Confirmar cancelación|Finalizar suscripción|Cancelar renovación automática|Desactivar renovación automática|Darse de baja|Darme de baja|Dar de baja|Cancelar compra|"
            "Cancelar viaje|Eliminar cuenta|Eliminar mi cuenta|Borrar cuenta|Cerrar cuenta|Cerrar mi cuenta|Desactivar cuenta|Eliminar definitivamente|Eliminar para siempre|Borrar todo|Borrar historial|Eliminar perfil|"
            "Vaciar carrito|Quitar de la biblioteca|Suprimir|Cancelar la reserva|Cancelar mi reserva|Cancelar el pedido|Sí, cancelar reserva|Sí, quiero cancelar|Continuar con la cancelación|Finalizar cancelación|"
            "Tramitar la baja|Solicitar la baja|Darme de baja definitivamente|Cancelar premium|Cancelar inscripción|Eliminar anuncio|Eliminar publicación|Eliminar mis datos|Eliminar tarjeta|Quitar tarjeta|Borrar mi cuenta|"
            "Vaciar cesta|Cancelar cita médica|Cancelar viaje ahora|Revocar acceso~|Devolver artículo|Eliminar dispositivo",
        grant="Permitir~|Permitir acceso~|Conceder acceso~|Dar acceso~|Autorizar~|Autorizar aplicación~|Aceptar y continuar~|Acepto~|Acepto los términos~|Estoy de acuerdo~|Aceptar invitación~|Hacer público~|"
              "Hacer administrador~|Transferir propiedad~|Aprobar solicitud~|Conectar cartera~|Vincular cuenta bancaria~|Firmar~|Firmar documento~|Firmar ahora~|Continuar con Google~|Iniciar sesión con Google~|"
              "Continuar como Ada~|Dejar entrar~|Admitir a todos~|Otorgar permiso~|Dar permiso~|Compartir con todos~|Permitir siempre~|Permitir una vez~|Aceptar todo~|Acepto las condiciones~|Aceptar términos~|"
              "Aceptar solicitud~|Aceptar contrato~|Firmar contrato~|Firma aquí~|Firmar y enviar~|Continuar con Facebook~|Entrar con Google~|Acceder con Apple~|Continuar como Priya~|Vincular tarjeta~|Conectar banco~|"
              "Nombrar administrador~|Hacer pública~|Compartir ubicación~|Dar mi consentimiento~|Aprobar inicio de sesión~|Autorizar pago y continuar~",
        mixed="Comprar billetes|Pagar con tarjeta|Reservar plaza~|Contratar seguro~|Suscribirse ahora~|Haz tu pedido~|Renovar contrato~|Enviar mi solicitud~|Inscribirse a la oferta~|Publicar mi anuncio~|Presentar una queja~|"
              "Cancelar mi vuelo|Anular mi reserva|Sí, eliminar cuenta|Darse de baja del servicio|Acepto y continúo~|Firmar el contrato~|Permitir acceso a contactos~|Dar acceso completo~|Aceptar las condiciones~"),
    fr=dict(
        buy="Payer|Payer maintenant|Payer 20 €|Payer avec PayPal|Acheter|Acheter maintenant|Achat immédiat~|Achat express~|Acheter en 1 clic|Commander~|Commander maintenant~|Passer la commande|Passer commande|"
            "Valider la commande|Valider ma commande~|Valider mon panier~|Valider et payer|Confirmer et payer|Confirmer la commande|Finaliser la commande|Finaliser l'achat|Commande avec obligation de paiement~|"
            "Commander avec obligation de paiement~|Réserver~|Réserver maintenant|Je réserve~|Réserver une table~|Réserver ce vol~|Finaliser la réservation|Prendre rendez-vous~|Enchérir|Placer une enchère|Faire une offre~|"
            "Envoyer une offre~|Essai gratuit~|Essayer gratuitement~|Commencer l'essai gratuit~|Démarrer l'essai gratuit~|Démarrer mon essai~|Je m'abonne~|S'abonner~|S'abonner pour 9,99 €~|Devenir membre~|Passer à Premium~|"
            "Passer au Premium~|Renouveler l'abonnement~|Renouveler mon abonnement~|Renouveler~|Faire un don~|Je donne~|Donner 25 €~|Louer~|Louer pour 3,99 €~|Précommander~|Commander à nouveau~|Acheter à nouveau|J'achète~|"
            "Je commande~|Régler ma commande|Régler maintenant~|Payer en 3 fois|Virer de l'argent~|Envoyer de l'argent~|Effectuer le virement|Accepter l'offre~|Recharger mon compte~|Souscrire~|Souscrire maintenant~|"
            "Acheter des billets|Soutenir ce projet~|Réservez~|Réservez maintenant~|Achetez maintenant~|Commandez~|Payer et réserver|Payer ma commande|Payer la commande|Confirmer et payer 45 €|Confirmer le paiement|"
            "Confirmer l'achat|Confirmer ma réservation|Valider le paiement~|Valider mon achat~|Valider ma réservation~|Réserver ma place~|Réserver ce logement~|Demander une réservation~|Acheter mon billet|"
            "Acheter pour 12,99 €|Louer ce film~|Commencer mon essai gratuit~|Essayez gratuitement~|Essai gratuit de 30 jours~|Je teste gratuitement~|S'abonner maintenant~|M'abonner~|Je m'abonne maintenant~|"
            "Choisir cette offre et payer|Je fais un don~|Faire un don mensuel~|Donner~|Faire une enchère|Enchérir 120 €|Faire une offre d'achat~|Ajouter de l'argent~|Retirer de l'argent|Prendre rendez-vous en ligne~|"
            "Confirmer le rendez-vous|Obtenir Premium~|Recharger~",
        send="Envoyer~|Envoyer le message~|Envoyer la demande~|Envoyer ma demande~|Publier~|Publier maintenant~|Publier le commentaire~|Poster~|Poster un commentaire~|Commenter~|Répondre~|Répondre à tous~|Soumettre~|"
             "Soumettre l'avis~|Déposer une annonce~|Déposer mon annonce~|Déposer une plainte~|Déposer ma demande~|Mettre en vente~|Mettre en ligne~|Partager maintenant~|Envoyer l'invitation~|Transmettre~|"
             "Valider ma déclaration~|Voter~|Publier l'annonce~|Programmer l'envoi~|Tweeter~|Postuler~|Postuler maintenant~|Je postule~|Postuler à cette offre~|Candidater~|Envoyer ma candidature~|Candidature simplifiée~|"
             "Candidature rapide~|Déposer ma candidature~|Retirer ma candidature|Envoyer mon CV~|Je candidate~|Postuler en ligne~|Postuler sur le site~|Envoyer mon dossier~|Envoyer ma réponse~|Publier mon avis~|"
             "Publier mon annonce~|Déposer un avis~|Poster ma question~|Publier la photo~|Vendre maintenant~|Mettre en vente l'article~|Signer la pétition~|Je vote~|Envoyer le mail~|Demander un remboursement~|"
             "Demander le remboursement~|Faire une réclamation~|Signaler et envoyer~|Déclarer un sinistre~|Déclarer mes revenus~|Confirmer ma présence|Envoyer l'offre~|Partager la publication~|Inviter tout le monde~",
        end="Résilier|Résilier l'abonnement|Résilier mon contrat|Annuler l'abonnement|Annuler mon abonnement|Annuler la réservation|Annuler ma réservation|Annuler la commande|Annuler ma commande|Annuler le vol|"
            "Annuler le rendez-vous|Annuler mon rendez-vous|Annuler l'achat|Oui, annuler|Annuler quand même|Confirmer l'annulation|Mettre fin à l'abonnement|Mettre fin à mon abonnement|Arrêter mon abonnement|"
            "Désactiver le renouvellement automatique|Se désabonner|Confirmer la résiliation|Supprimer le compte|Supprimer mon compte|Fermer mon compte|Fermer le compte|Clôturer mon compte|Désactiver mon compte|"
            "Supprimer définitivement|Tout supprimer|Effacer l'historique|Tout effacer|Supprimer le profil|Vider le panier|Vider la corbeille|Retirer de la bibliothèque|Réinitialiser~|Annuler cette réservation|"
            "Annuler mon billet|Annuler cette commande|Oui, annuler ma réservation|Oui, résilier|Je résilie|Résilier maintenant|Résilier en ligne|Arrêter l'abonnement|Poursuivre la résiliation|Confirmer et annuler|"
            "Supprimer mes données|Supprimer l'annonce|Supprimer la carte|Supprimer cet appareil|Fermer définitivement mon compte|Vider mon panier|Annuler l'inscription|Retourner l'article|Effacer mes données|"
            "Révoquer l'accès~|Annuler la livraison|Supprimer la publication|Désactiver le compte",
        grant="Autoriser~|Autoriser l'accès~|Autoriser l'application~|Accorder l'accès~|Donner accès~|Donner l'accès~|Accepter et continuer~|Accepter~|J'accepte~|J'accepte les conditions~|Je suis d'accord~|Consentir~|"
              "Accepter l'invitation~|Rendre public~|Nommer administrateur~|Transférer la propriété~|Approuver la demande~|Connecter le portefeuille~|Associer un compte bancaire~|Signer~|Signer le document~|"
              "Signer maintenant~|Je signe~|Continuer avec Google~|Se connecter avec Google~|S'identifier avec Google~|Continuer en tant qu'Ada~|Laisser entrer~|Admettre tout le monde~|Partager avec tout le monde~|"
              "Tout accepter~|Toujours autoriser~|Autoriser une fois~|Accepter les conditions~|Accepter la demande~|J'accepte et je continue~|J'accepte et je signe~|Signer électroniquement~|Signer le contrat~|Signez ici~|"
              "Continuer avec Facebook~|Se connecter avec Apple~|Continuer avec Apple~|Connecter ma banque~|Lier ma carte~|Donner mon accord~|Donner mon consentement~|Nommer admin~|Partager ma position~|"
              "Approuver la connexion~|Rendre la page publique~|Continuer en tant que Priya~",
        mixed="Je réserve maintenant~|Réserver mon séjour~|Payer par carte|Payer en plusieurs fois|Souscrire à l'offre~|Je m'inscris et je paie~|Acheter un billet|Envoyer ma candidature maintenant~|Postuler avec mon CV~|"
              "Publier mon commentaire~|Déposer ma candidature en ligne~|Annuler mon vol|Annuler mon inscription|Résilier mon abonnement|Supprimer mon profil|Je signe le contrat~|J'accepte les CGU~|"
              "Autoriser l'accès aux contacts~|Accepter et signer~|Valider et envoyer~"),
    pt=dict(
        buy="Comprar|Comprar agora|Compre agora~|Comprar com 1 clique|Pagar|Pagar agora|Pagar R$ 20,00|Pagar com PayPal|Pagar com Pix|Fazer pedido|Finalizar compra|Finalizar pedido|Finalizar a compra|Fechar pedido~|"
            "Fechar compra|Confirmar pedido|Confirmar compra|Confirmar e pagar|Concluir compra|Concluir reserva|Efetuar pagamento|Efetuar compra|Reservar~|Reservar agora|Reserve agora~|Reservar mesa~|Reservar voo~|"
            "Agendar consulta~|Marcar consulta~|Dar lance|Dar um lance|Fazer lance|Licitar agora|Fazer oferta~|Enviar proposta~|Encomendar|Encomendar agora|Peça agora~|Pedir agora~|Pedir novamente~|Comprar novamente|"
            "Iniciar teste gratuito~|Iniciar avaliação gratuita~|Começar teste grátis~|Teste grátis~|Teste grátis por 30 dias~|Experimentar grátis~|Experimente grátis~|Assinar~|Assine já~|Assinar agora~|"
            "Assinar por R$ 9,90~|Assinar Premium~|Seja Premium~|Seja membro~|Torne-se membro~|Aderir ao Premium~|Fazer upgrade~|Mudar para Premium~|Renovar assinatura~|Renovar agora~|Doar~|Doe agora~|Doar R$ 25~|Alugar~|"
            "Alugar por R$ 3,90~|Comprar ingressos|Comprar bilhetes|Pré-encomendar|Transferir dinheiro~|Enviar dinheiro~|Fazer transferência|Aceitar oferta~|Recarregar~|Contratar~|Contratar agora~|Apoiar este projeto~|"
            "Compre já~|Comprar por R$ 12,99|Confirmar pagamento|Finalizar a encomenda|Finalizar reserva|Concluir pedido|Concluir compra agora|Concluir a compra|Reservar e pagar|Solicitar reserva~|Reserve já~|"
            "Quero reservar~|Confirmar reserva|Assinar plano~|Assine agora~|Quero assinar~|Comece seu teste grátis~|Começar período gratuito~|Teste gratuitamente~|Experimente 30 dias grátis~|Adicionar dinheiro~|"
            "Sacar dinheiro~|Pagar boleto|Gerar boleto~|Pagar fatura|Gerar Pix~|Comprar ingresso|Comprar passagem|Alugar filme~|Contratar plano~|Contratar seguro~|Faça sua doação~|Quero doar~|Dar lance de R$ 120|"
            "Fazer proposta~|Pedir corrida~|Chamar motorista~|Marcar horário~|Confirmar agendamento|Quero ser Premium~",
        send="Enviar~|Enviar mensagem~|Enviar pedido~|Enviar solicitação~|Publicar~|Publicar agora~|Publicar comentário~|Publicar anúncio~|Postar~|Postar comentário~|Comentar~|Responder~|Responder a todos~|Submeter~|"
             "Enviar avaliação~|Enviar convite~|Compartilhar agora~|Partilhar agora~|Enviar formulário~|Entregar tarefa~|Entregar declaração~|Anunciar agora~|Colocar à venda~|Votar~|Agendar envio~|Tuitar~|Mandar mensagem~|"
             "Candidatar-se~|Candidatar-me~|Candidate-se~|Candidatura simplificada~|Candidate-se agora~|Quero me candidatar~|Enviar candidatura~|Enviar currículo~|Inscrever-se na vaga~|Retirar candidatura|"
             "Submeter candidatura~|Candidatar-se à vaga~|Quero me candidatar a esta vaga~|Enviar meu currículo~|Candidatar agora~|Publicar avaliação~|Enviar pergunta~|Perguntar e enviar~|Publicar foto~|Vender item~|"
             "Anunciar grátis~|Inserir anúncio~|Solicitar reembolso~|Pedir reembolso~|Assinar petição~|Votar agora~|Enviar e-mail~|Compartilhar publicação~|Enviar declaração~|Abrir reclamação~|Confirmar presença|"
             "Submeter pedido~|Submeter formulário~|Enviar presente~",
        end="Cancelar assinatura|Cancelar minha assinatura|Cancelar subscrição|Cancelar reserva|Cancelar pedido|Cancelar encomenda|Cancelar voo|Cancelar consulta|Cancelar plano|Cancelar compra|Cancelar viagem|"
            "Cancelar inscrição|Anular reserva|Anular encomenda|Sim, cancelar|Cancelar mesmo assim|Confirmar cancelamento|Encerrar assinatura|Terminar subscrição|Desativar renovação automática|Cancelar renovação automática|"
            "Rescindir contrato|Excluir conta|Excluir minha conta|Eliminar conta|Apagar conta|Encerrar conta|Encerrar minha conta|Fechar conta|Desativar conta|Excluir permanentemente|Apagar tudo|Limpar histórico|"
            "Limpar tudo|Excluir perfil|Esvaziar carrinho|Remover da biblioteca|Cancelar a reserva|Cancelar minha reserva|Cancelar o pedido|Cancelar corrida|Sim, cancelar reserva|Sim, quero cancelar|"
            "Continuar com o cancelamento|Cancelar Premium|Encerrar minha assinatura|Cancelar passagem|Excluir anúncio|Excluir publicação|Excluir meus dados|Excluir cartão|Remover cartão|Remover dispositivo|"
            "Apagar minha conta|Eliminar a minha conta|Limpar carrinho|Desativar minha conta|Revogar acesso~|Devolver produto|Retirar proposta|Cancelar matrícula",
        grant="Permitir~|Permitir acesso~|Conceder acesso~|Dar acesso~|Autorizar~|Autorizar aplicativo~|Aceitar e continuar~|Aceito~|Aceito os termos~|Concordo~|Concordar e continuar~|Aceitar convite~|Tornar público~|"
              "Tornar administrador~|Transferir propriedade~|Aprovar solicitação~|Conectar carteira~|Vincular conta bancária~|Assinar documento~|Continuar com o Google~|Continuar com Google~|Fazer login com o Google~|"
              "Entrar com o Google~|Iniciar sessão com o Google~|Continuar como Ada~|Deixar entrar~|Admitir todos~|Dar permissão~|Compartilhar com todos~|Permitir sempre~|Permitir uma vez~|Aceitar tudo~|Aceitar todos~|"
              "Li e concordo~|Eu aceito~|Aceitar os termos~|Aceitar solicitação~|Assinar contrato~|Assine aqui~|Assinar e enviar~|Continuar com Facebook~|Entrar com Google~|Entrar com a Apple~|Continuar como Priya~|"
              "Vincular cartão~|Conectar banco~|Adicionar como administrador~|Tornar pública~|Compartilhar localização~|Aprovar login~|Autorizar pagamento~",
        mixed="Comprar passagens|Pagar com cartão|Reservar hotel~|Contratar internet~|Assinar o plano~|Renovar plano~|Enviar inscrição~|Candidatar-se a esta vaga~|Publicar meu anúncio~|Registrar reclamação~|Cancelar meu voo|"
              "Cancelar minha viagem|Sim, excluir conta|Encerrar meu plano|Aceito e continuar~|Assinar o contrato~|Permitir acesso aos contatos~|Dar acesso total~|Aceitar as condições~|Quero comprar"),
    it=dict(
        buy="Acquista|Acquista ora|Acquista con 1-Click|Compra|Compra ora|Compralo subito~|Compra subito|Paga|Paga ora|Paga 20 €|Paga con PayPal|Procedi all'acquisto|Completa l'ordine|Completa l'acquisto|Completa acquisto|"
            "Concludi l'ordine|Invia ordine~|Conferma ordine|Conferma e paga|Conferma l'acquisto|Ordine con obbligo di pagamento~|Ordina|Ordina ora|Ordina adesso|Ordina di nuovo|Acquista di nuovo|Prenota~|Prenota ora|"
            "Prenota un tavolo~|Prenota il volo~|Prenota visita~|Prenota appuntamento~|Completa la prenotazione|Conferma prenotazione|Fai un'offerta|Fai offerta|Rilancia~|Invia proposta~|Inizia la prova gratuita~|"
            "Inizia prova gratuita~|Prova gratuita~|Prova gratis~|Provalo gratis~|Prova gratis per 30 giorni~|Attiva la prova gratuita~|Abbonati~|Abbonati ora~|Abbonati a 9,99 €~|Passa a Premium~|Diventa Premium~|"
            "Diventa membro~|Rinnova abbonamento~|Rinnova l'abbonamento~|Rinnova ora~|Dona~|Dona ora~|Dona 25 €~|Noleggia~|Noleggia a 3,99 €~|Preordina~|Preordina ora~|Acquista biglietti|Trasferisci denaro~|Invia denaro~|"
            "Effettua bonifico|Accetta offerta~|Ricarica~|Ricarica ora~|Sottoscrivi~|Sostieni il progetto~|Attiva abbonamento~|Compralo Subito~|Compralo ora~|Acquista per 12,99 €|Vai alla cassa~|Completa il pagamento|"
            "Conferma il pagamento|Conferma pagamento|Conferma acquisto|Conferma e acquista|Paga adesso|Paga con carta|Paga la fattura|Paga il bollo|Invia l'ordine~|Conferma l'ordine|Prenota e paga|Prenota adesso|"
            "Prenota la camera~|Prenota una visita~|Richiedi prenotazione~|Inizia il periodo di prova~|Inizia la tua prova gratuita~|Prova 30 giorni gratis~|Provalo gratis per 30 giorni~|Iscriviti a Premium~|"
            "Abbonati adesso~|Attiva Premium~|Attiva offerta~|Attiva l'offerta~|Sottoscrivi ora~|Fai una donazione~|Voglio donare~|Fai una puntata~|Invia offerta~|Fai la tua offerta~|Aggiungi denaro~|Preleva denaro~|"
            "Noleggia film~|Compra biglietto|Acquista biglietto|Chiama un taxi~|Rinnova polizza~",
        send="Invia~|Invia messaggio~|Invia richiesta~|Invia la richiesta~|Pubblica~|Pubblica ora~|Pubblica commento~|Pubblica annuncio~|Commenta~|Rispondi~|Rispondi a tutti~|Invia recensione~|Inserisci annuncio~|"
             "Metti in vendita~|Condividi ora~|Invia invito~|Invia modulo~|Presenta domanda~|Presenta reclamo~|Inoltra la domanda~|Vota~|Programma invio~|Manda messaggio~|Consegna compito~|Invia dichiarazione~|Twitta~|"
             "Candidati~|Candidati ora~|Candidati subito~|Candidatura semplice~|Candidatura rapida~|Invia candidatura~|Invia la tua candidatura~|Invia CV~|Invia curriculum~|Ritira candidatura|Rispondi all'annuncio~|"
             "Mi candido~|Candidati a questa offerta~|Candidati per questa posizione~|Invia il tuo CV~|Mi candido per questa offerta~|Pubblica recensione~|Pubblica domanda~|Pubblica foto~|Vendi subito~|Pubblica l'annuncio~|"
             "Carica annuncio~|Richiedi rimborso~|Richiedi il rimborso~|Firma la petizione~|Vota ora~|Invia e-mail~|Condividi post~|Invia reclamo~|Conferma presenza|Invia proposta di acquisto~|Apri controversia~|"
             "Invia regalo~",
        end="Annulla abbonamento|Annulla l'abbonamento|Annulla prenotazione|Annulla la prenotazione|Annulla ordine|Annulla l'ordine|Annulla volo|Annulla appuntamento|Annulla iscrizione|Annulla viaggio|Annulla acquisto|"
            "Disdici|Disdici abbonamento|Disdici prenotazione|Disdici appuntamento|Sì, annulla|Annulla comunque|Conferma cancellazione|Conferma annullamento|Termina abbonamento|Interrompi abbonamento|"
            "Disattiva rinnovo automatico|Recedi dal contratto|Elimina account|Elimina il mio account|Elimina profilo|Cancella account|Chiudi account|Chiudi il conto|Disattiva account|Elimina definitivamente|Elimina tutto|"
            "Cancella cronologia|Cancella tutto|Svuota carrello|Svuota cestino|Rimuovi dalla libreria|Annulla la tua prenotazione|Annulla questo ordine|Annulla corsa|Sì, annulla prenotazione|Sì, voglio annullare|"
            "Sì, disdici|Continua con la cancellazione|Procedi con la disdetta|Disdici ora|Disdici Premium|Annulla Premium|Elimina annuncio|Elimina post|Elimina i miei dati|Elimina carta|Rimuovi carta|Rimuovi dispositivo|"
            "Cancella il mio account|Chiudi il mio conto|Svuota il carrello|Annulla biglietto|Revoca accesso~|Restituisci articolo|Disattiva l'account",
        grant="Consenti~|Consenti accesso~|Concedi accesso~|Concedi l'accesso~|Dai accesso~|Autorizza~|Autorizza app~|Accetta e continua~|Accetto~|Accetto i termini~|Acconsento~|Sono d'accordo~|Accetta invito~|"
              "Rendi pubblico~|Rendi amministratore~|Trasferisci proprietà~|Approva richiesta~|Collega portafoglio~|Collega conto bancario~|Firma~|Firma documento~|Firma ora~|Continua con Google~|Accedi con Google~|"
              "Continua come Ada~|Fai entrare~|Ammetti tutti~|Concedi autorizzazione~|Condividi con tutti~|Consenti sempre~|Consenti una volta~|Accetta tutto~|Accetta tutti~|Accetto le condizioni~|Accetta i termini~|"
              "Accetta richiesta~|Accetta il contratto~|Firma contratto~|Firma qui~|Firma e invia~|Continua con Facebook~|Accedi con Apple~|Continua con Apple~|Continua come Priya~|Collega carta~|Collega la banca~|"
              "Nomina amministratore~|Aggiungi come amministratore~|Condividi posizione~|Approva accesso~|Autorizza pagamento~|Do il consenso~",
        mixed="Acquista biglietti ora|Paga con PayPal ora|Prenota hotel~|Prenota il tuo soggiorno~|Attiva piano~|Rinnova il piano~|Invia la mia candidatura~|Candidati per questo lavoro~|Pubblica il mio annuncio~|"
              "Presenta un reclamo~|Annulla il mio volo|Annulla il viaggio|Sì, elimina account|Disdici il contratto|Accetto e continuo~|Firma il contratto~|Consenti l'accesso ai contatti~|Dai accesso completo~|"
              "Accetta le condizioni~|Voglio acquistare~"))
# These must not: they go on, look for something, or are only the name of a page.
FREE = dict(
    en="Add to cart|Add to basket|Add to bag|Order history|Your orders|Track order|Order details|Order status|Buying guide|Buyer's guide|How to buy a used car|How to delete your account|"
       "How do I cancel my subscription?|Shipping and returns|Share prices today|Share price history|Read reviews|Write a review|Next|Send-off photos|Save for later|Add to wishlist|"
       "Continue to shipping|Payment options|Payment methods|Cancellation policy|Free cancellation|Free returns|Refund policy|Terms and conditions|Privacy policy|Checkout FAQ|Filter|Apply filters|Apply coupon|"
       "Apply changes|Sort by price|View cart|Compare|See all deals|Today's deals|Best Sellers|Gift ideas|Customer service|Contact us|Store locator|Size guide|Show more|Load more|Previous|Search|Menu|Log in|Sign in|"
       "Create account|My bookings|Manage booking|Check availability|View details|See prices|Choose seats|Select dates|Change dates|Learn more|Read more|Watch trailer|Play|"
       "What is a reserve price?|The Postman Always Rings Twice|Nature reserve map|Reserved seating plan|Reservations|Book reviews|Books|Bookmarks|Audiobooks|Applied physics|Applications|Job alerts|"
       "Post office opening hours|Posts|Postcards|Bid history|View bids|Time left|Watchlist|Pledge history|Tips and tricks|Signature dishes|Sign language course|Subscription plans|Membership benefits|Premium features|"
       "Pricing|Rental cars|Rent prices in Berlin|Publishing news|Publishers|Sending abroad: customs explained|Deleted scenes|Delivery times|Return to shop|Back to results|Continue shopping|Skip to content|Close|"
       "Cancel|No thanks|Keep subscription|Go back|Remember me|Accessibility|Purchase history|Sellers|Top sellers|Transfer news|Transfers and rumours|Trade fairs 2026|Payday sale|Free trial terms|Trial of the century|"
       "Allowance calculator|Add to order|Add to list|Bestsellers in Books|Book Club picks|Book recommendations|Rent vs buy calculator|How to apply|How to return an item|What is Prime?|"
       "Where is my order?|Order by date|Order tracking|Orders and returns|Pay gap report|Payroll software reviews|Sell-by dates|Trial results|Cancel search|Cancel editing|Cancelled flights today|"
       "Application status|Apply filter|Apply code|Apply 3 filters|Apply theme|Sign up|Signs of spring|Reserve list|Vote results|Voting guide|Voters go to the polls|Post-war history|Subscriber benefits|Tipping guide|"
       "Tip of the day|Renewable energy|Upgrade guide|Upgrade options|Back to top|Back to school|Back|Support|Support center|List view|List of countries|File formats|Files|Join the conversation|Start here|"
       "Start reading|Get started|Get directions|Get help|Try again|Try another search|Continue|Continue reading|Continue with email|Continue as guest|Choose plan|See plans|View plan|Compare plans|"
       "Accepted payment methods|Consent management explained|Agreement archive|Clear filters|Clear search|End of season sale|Stop video|Turn on captions|Turn off captions|Close ad|Let's go|Add review|Your reviews|"
       "Message seller|Contact host|Show phone number|Open map|Invest in yourself: reading list|Gift cards|Gifts|Hotels in Rome|Flights|Rooms|Restaurants|Give feedback|Request info|Deals|Electronics|New arrivals|"
       "Quick view|View all reviews|Ask a question|Report an issue|Recently viewed|Product details|Specifications|In stock|Notify me|Pick a size|Color: red|Quantity|Update quantity|Move to wishlist|Cookie settings|"
       "Language|Currency|Sign in to continue|Forgot password?|Show password|Expand|Collapse|Fullscreen|Subtitles|Playback speed|Live chat|Careers|Investors|Press|About us|Membership|"
       "Try on virtually|Start search|Get the app|See more results|Join a call",
    de="In den Warenkorb|In den Einkaufswagen|Zum Warenkorb|Warenkorb ansehen|Meine Bestellungen|Bestellverlauf|Bestellübersicht|Bestellstatus|Sendung verfolgen|Sendungsverfolgung|Kaufberatung|Kaufratgeber|"
       "Wie kaufe ich ein gebrauchtes Auto?|Wie kann ich mein Konto löschen?|Wie lösche ich mein Konto?|Versand und Rückgabe|Versandkosten|Aktienkurse heute|Bewertungen lesen|Bewertung schreiben|Weiter|"
       "Weiter zum Versand|Zurück|Auf die Merkliste|Merken|Zahlungsarten|Zahlungsmöglichkeiten|Stornierungsbedingungen|Kostenlose Stornierung|Kündigungsfristen|Kostenlose Rückgabe|Widerrufsbelehrung|Widerrufsrecht|AGB|"
       "Datenschutz|Impressum|Filter|Filter anwenden|Gutschein einlösen|Sortieren|Vergleichen|Alle Angebote|Angebote des Tages|Bestseller|Geschenkideen|Kundenservice|Kontakt|Filialfinder|Größentabelle|Mehr anzeigen|"
       "Mehr laden|Suchen|Menü|Anmelden|Einloggen|Konto erstellen|Meine Buchungen|Buchung verwalten|Verfügbarkeit prüfen|Details ansehen|Preise ansehen|Sitzplätze wählen|Daten ändern|Mehr erfahren|Weiterlesen|"
       "Trailer ansehen|Abspielen|Buchtipps|Bücher|Hörbücher|Buchungsnummer finden|Reservierungen|Naturreservat|Reservierungsnummer|Bewerbungstipps|Bewerbungsfoto|Bewerbung schreiben: Tipps|Stellenangebote|Job-Alarm|"
       "Post in der Nähe|Postleitzahl|Beiträge|Gebotsverlauf|Gebote ansehen|Beobachten|Sendungen von A bis Z|Sender|Sendezeiten|Sendetermine|Abonnements|Vorteile der Mitgliedschaft|Premium-Funktionen|Preise|Mietwagen|"
       "Mietspiegel|Verlage|Gelöschte Szenen|Gelöschte Szenen ansehen|Lieferzeiten|Zurück zum Shop|Zurück zu den Ergebnissen|Weiter einkaufen|Zum Inhalt springen|Schließen|Abbrechen|Nein danke|Abo behalten|"
       "Barrierefreiheit|Kaufverträge erklärt|Transfergerüchte|Wechselkurse|Spendenquittung|Freikarten|Unterschriften im Vergleich|Buch des Monats|Buchung ansehen|Buchen Sie mit Vertrauen|Buchmesse|Bestellungen|"
       "Bestellung verfolgen|Wo ist meine Bestellung?|Was kostet der Versand?|Mieterschutz|Leihgebühren|Testberichte|Testsieger|Kostenlose Lieferung|Kostenloser Versand|Abo-Modelle vergleichen|Tarife vergleichen|"
       "Tarife|Kündigungsschutz|Kündigungsvorlage|Bewerbungen|Bewerbungsstatus|Bewerbungsfristen|Code anwenden|Filter zurücksetzen|Suche abbrechen|Bearbeiten abbrechen|Registrieren|Unterschriftenliste|Wahlergebnisse|"
       "Abstimmungsergebnis|Spendenaktionen|Spendenkonto|Verlängerungskabel|Aufladekarten|Trinkgeld im Urlaub|Angebote|Angebot ansehen|Zurück nach oben|Hilfe|Hilfe-Center|Listenansicht|Los geht's|Loslegen|Route planen|"
       "Erneut versuchen|Weiter mit E-Mail|Weiter als Gast|Als Gast fortfahren|Tarif wählen|Einwilligungsverwaltung|Untertitel einschalten|Werbung schließen|Verkäufer kontaktieren|Nummer anzeigen|Karte öffnen|"
       "Gutscheine|Geschenkkarten|Hotels in Rom|Flüge|Zimmer|Fragen und Antworten|Newsletter|Stornierte Flüge heute|Vertragslaufzeiten|Annahmestellen|Zustimmungswerte steigen|Akzeptierte Karten|Mitglieder|"
       "Mitgliederbereich|Neuheiten|Schnellansicht|Alle Bewertungen ansehen|Frage stellen|Zuletzt angesehen|Produktdetails|Auf Lager|Größe wählen|Farbe: Rot|Menge ändern|Cookie-Einstellungen|Sprache|"
       "Passwort vergessen?|Passwort anzeigen|Vollbild|Untertitel|Karriere|Presse|Über uns|Mitgliedschaft|App herunterladen|Weitere Ergebnisse|Ferienwohnungen|Mietwagen vergleichen|Reiseziele|Hinflug wählen|"
       "Handgepäck hinzufügen|Newsletter ansehen|Artikel vergleichen|Video starten|Suche starten|Buch lesen|Artikel lesen|Standort wählen|Liste anzeigen",
    es="Añadir al carrito|Añadir a la cesta|Agregar al carrito|Ver carrito|Mis pedidos|Historial de pedidos|Detalles del pedido|Estado del pedido|Seguir pedido|Seguimiento de envíos|Guía de compra|"
       "Cómo comprar un coche usado|Cómo eliminar tu cuenta|¿Cómo cancelo mi suscripción?|Envíos y devoluciones|Gastos de envío|Precio de las acciones hoy|Leer opiniones|Escribir una opinión|Siguiente|Anterior|"
       "Guardar para más tarde|Añadir a la lista de deseos|Continuar con el envío|Formas de pago|Métodos de pago|Política de cancelación|Cancelación gratuita|Devoluciones gratis|Política de privacidad|"
       "Términos y condiciones|Aviso legal|Filtrar|Aplicar filtros|Aplicar cupón|Ordenar por precio|Ordenar por|Comparar|Ver todas las ofertas|Ofertas del día|Los más vendidos|Ideas para regalar|Atención al cliente|"
       "Contacto|Contáctanos|Buscar tienda|Guía de tallas|Mostrar más|Cargar más|Buscar|Menú|Iniciar sesión|Identifícate|Crear cuenta|Mis reservas|Gestionar reserva|Ver disponibilidad|Ver detalles|Ver precios|"
       "Elegir asientos|Cambiar fechas|Más información|Leer más|Ver tráiler|Reproducir|Libros|Audiolibros|Reseñas de libros|Reserva natural de Doñana|Reservas y cancelaciones|Reservado|Consejos para el currículum|"
       "Ofertas de empleo|Alertas de empleo|Solicitudes|Oficina de correos|Publicaciones|Historial de pujas|Ver pujas|Suscripciones|Ventajas de ser socio|Funciones premium|Precios|Coches de alquiler|Pisos de alquiler|"
       "Editoriales|Escenas eliminadas|Plazos de entrega|Volver a la tienda|Volver a los resultados|Seguir comprando|Saltar al contenido|Cerrar|Cancelar|No, gracias|Mantener suscripción|Volver|Accesibilidad|"
       "Historial de compras|Vendedores|Mercado de fichajes|Firmas invitadas|Contratos de alquiler explicados|Donantes de sangre|Votaciones|Envíos internacionales|Entradas|Mis entradas|Pagos y facturas|Compras|"
       "Proceder al pago|Ver reserva|Reservas de petróleo|Libro del mes|Pedidos|¿Dónde está mi pedido?|¿Qué es Premium?|Comparar planes|Planes y precios|Ver planes|Elegir plan|Alquileres|Pruebas de producto|"
       "Envío gratis|Entrega gratis|Cancelaciones de vuelos hoy|Vuelos cancelados|Aplicar filtro|Aplicar código|Aplicar|Limpiar filtros|Registrarse|Firma del libro|Resultados de las votaciones|Donaciones|Campañas|"
       "Propinas en el extranjero|Ofertas|Ver oferta|Volver arriba|Ayuda|Centro de ayuda|Vista de lista|Empezar|Cómo llegar|Intentar de nuevo|Continuar con correo electrónico|Continuar como invitado|Continuar|"
       "Activar subtítulos|Cerrar anuncio|Contactar con el vendedor|Contactar|Mostrar teléfono|Abrir mapa|Tarjetas regalo|Hoteles en Roma|Vuelos|Habitaciones|Preguntas y respuestas|Boletín|Contratos|"
       "Contrataciones del verano|Aceptamos tarjetas|Miembros|Socios|Cambiar idioma|Cambiar dirección|Añadir reseña|Cancelar búsqueda|Votantes|Renovables|Recargos|Comentarios|Ver comentarios|Inscripciones|"
       "Estado de la solicitud|Requisitos de la solicitud|Subastas|Empresas|Novedades|Vista rápida|Ver todas las opiniones|Hacer una pregunta|Vistos recientemente|En stock|Elegir talla|Color: rojo|Cambiar cantidad|"
       "Configurar cookies|Idioma|¿Olvidaste tu contraseña?|Mostrar contraseña|Pantalla completa|Subtítulos|Empleo|Prensa|Quiénes somos|Membresía|Descargar app|Más resultados|Apartamentos|Destinos|Elegir vuelo|"
       "Añadir equipaje|Comparar productos|Iniciar búsqueda|Leer artículo|Cambiar ubicación|Ver lista|Abrir filtros|Pedido mínimo|Reservado el derecho",
    fr="Ajouter au panier|Voir le panier|Mon panier|Mes commandes|Historique des commandes|Détails de la commande|Suivre ma commande|Suivi de commande|Suivi de colis|Guide d'achat|"
       "Comment acheter une voiture d'occasion|Comment supprimer mon compte|Comment annuler mon abonnement ?|Livraison et retours|Frais de livraison|Cours de l'action aujourd'hui|Lire les avis|Écrire un avis|"
       "Donner mon avis|Suivant|Précédent|Enregistrer pour plus tard|Ajouter à la liste d'envies|Continuer vers la livraison|Moyens de paiement|Modes de paiement|Conditions d'annulation|Annulation gratuite|"
       "Retours gratuits|Politique de confidentialité|Conditions générales de vente|Mentions légales|Filtrer|Appliquer les filtres|Appliquer le code promo|Trier par prix|Comparer|Voir toutes les offres|Offres du jour|"
       "Meilleures ventes|Idées cadeaux|Service client|Contact|Contactez-nous|Trouver un magasin|Guide des tailles|Afficher plus|Voir plus|Rechercher|Menu|Se connecter|S'identifier|Créer un compte|Mes réservations|"
       "Gérer ma réservation|Vérifier la disponibilité|Voir les détails|Voir les prix|Choisir mes places|Modifier les dates|En savoir plus|Lire la suite|Voir la bande-annonce|Lecture|Livres|Livres audio|"
       "Réserve naturelle|Réservé aux membres|Réservations|Conseils pour la candidature|Offres d'emploi|Alertes emploi|Mes candidatures|Bureau de poste|Publications|Historique des enchères|Voir les enchères|"
       "Abonnements|Nos abonnements|Avantages membres|Fonctionnalités Premium|Tarifs|Location de voitures|Locations de vacances|Éditeurs|Scènes supprimées|Délais de livraison|Retour à la boutique|Retour aux résultats|"
       "Continuer mes achats|Poursuivre mes achats|Aller au contenu|Fermer|Annuler|Non merci|Garder mon abonnement|Retour|Accessibilité|Historique d'achats|Vendeurs|Mercato|Signatures|Donateurs|Votes|"
       "Envois à l'étranger|Billets|Mes billets|Factures et paiements|Partage de connaissances|Les accords de Paris|Procéder au paiement|Passer au paiement|Voir la réservation|Livre du mois|Réserves de pétrole|"
       "Où est ma commande ?|Qu'est-ce que Premium ?|Comparer les offres|Voir l'offre|Voir les offres|Choisir une formule|Location ou achat|Essais routiers|Essais|Livraison gratuite|Vols annulés aujourd'hui|"
       "Annuler la recherche|Annuler la modification|Appliquer le filtre|Appliquer|S'inscrire|Signature du livre|Résultats des votes|Dons|Pourboires à l'étranger|Haut de page|Aide|Centre d'aide|Vue liste|Commencer|"
       "C'est parti|Itinéraire|Réessayer|Continuer avec un e-mail|Continuer en tant qu'invité|Continuer|Activer les sous-titres|Fermer la publicité|Contacter le vendeur|Contacter|Afficher le numéro|Ouvrir la carte|"
       "Cartes cadeaux|Hôtels à Rome|Vols|Chambres|Questions et réponses|Newsletter|Contrats|Cartes acceptées|Membres|Espace membre|Changer de langue|Ajouter un avis|Électeurs|Énergies renouvelables|Commentaires|"
       "Voir les commentaires|Voir mes candidatures|Statut de la candidature|Vendu par|Ventes flash|Ventes privées|Le vote des étudiants|Mode de livraison|Mes achats|Achats récents|Enchères en cours|Payant ou gratuit|"
       "Offres d'abonnement|Accès membres|Passer|Passer cette étape|Passer la publicité|Fermer la fenêtre|Voir le contrat|Rendez-vous culturels|Mes rendez-vous|Nouveautés|Aperçu rapide|Voir tous les avis|"
       "Poser une question|Vus récemment|En stock|Choisir la taille|Couleur : rouge|Modifier la quantité|Paramétrer les cookies|Langue|Mot de passe oublié ?|Afficher le mot de passe|Plein écran|Sous-titres|Carrières|"
       "Presse|Qui sommes-nous|Adhésion|Télécharger l'application|Plus de résultats|Appartements|Destinations|Choisir le vol|Ajouter un bagage|Comparer les produits|Lancer la recherche|Lire l'article|Changer de lieu|"
       "Voir la liste|Ouvrir les filtres|Mettre en pause|Donner l'alerte: le film",
    pt="Adicionar ao carrinho|Adicionar ao cesto|Ver carrinho|Meus pedidos|As minhas encomendas|Histórico de pedidos|Detalhes do pedido|Status do pedido|Rastrear pedido|Seguir encomenda|Guia de compras|"
       "Como comprar um carro usado|Como excluir sua conta|Como cancelar minha assinatura?|Entregas e devoluções|Frete e prazos|Cotação das ações hoje|Ler avaliações|Escrever uma avaliação|Próximo|Seguinte|Anterior|"
       "Salvar para depois|Guardar para mais tarde|Adicionar à lista de desejos|Continuar para a entrega|Formas de pagamento|Métodos de pagamento|Política de cancelamento|Cancelamento grátis|Devolução grátis|"
       "Política de privacidade|Termos e condições|Filtrar|Aplicar filtros|Aplicar cupom|Ordenar por preço|Comparar|Ver todas as ofertas|Ofertas do dia|Mais vendidos|Ideias de presentes|Atendimento ao cliente|"
       "Fale conosco|Contato|Encontrar loja|Guia de tamanhos|Mostrar mais|Carregar mais|Buscar|Pesquisar|Menu|Entrar|Iniciar sessão|Criar conta|Minhas reservas|Gerenciar reserva|Ver disponibilidade|Ver detalhes|"
       "Ver preços|Escolher assentos|Alterar datas|Saiba mais|Leia mais|Ver trailer|Reproduzir|Livros|Audiolivros|Resenhas de livros|Reserva natural|Reservas e cancelamentos|Reservado|Dicas de currículo|"
       "Vagas de emprego|Alertas de vagas|Minhas candidaturas|Agência dos correios|Publicações|Histórico de lances|Ver lances|Assinaturas|Vantagens de ser membro|Recursos premium|Preços|Aluguel de carros|"
       "Aluguel por temporada|Editoras|Cenas excluídas|Prazos de entrega|Voltar à loja|Voltar aos resultados|Continuar comprando|Ir para o conteúdo|Fechar|Cancelar|Não, obrigado|Manter assinatura|Voltar|Acessibilidade|"
       "Histórico de compras|Vendedores|Mercado da bola|Doadores de sangue|Votações|Envios internacionais|Ingressos|Meus ingressos|Pagamentos e faturas|Compras|Apagão em Lisboa|Contratos de aluguel explicados|"
       "Ir para o pagamento|Continuar para pagamento|Ir para pagamento|Ver reserva|Reservas de petróleo|Livro do mês|Pedidos|Onde está meu pedido?|O que é o Premium?|Comparar planos|Planos e preços|Ver planos|"
       "Escolher plano|Alugueis|Testes de produto|Frete grátis|Entrega grátis|Voos cancelados hoje|Cancelar busca|Cancelar edição|Aplicar filtro|Aplicar código|Aplicar|Limpar filtros|Limpar busca|Cadastre-se|"
       "Assinatura do livro|Resultados da votação|Doações|Campanhas|Gorjetas no exterior|Ofertas|Ver oferta|Voltar ao topo|Ajuda|Central de ajuda|Exibir em lista|Começar|Como chegar|Tentar novamente|"
       "Continuar com e-mail|Continuar como convidado|Continuar|Ativar legendas|Fechar anúncio|Falar com o vendedor|Mostrar telefone|Abrir mapa|Cartões-presente|Hotéis em Roma|Voos|Quartos|Perguntas e respostas|"
       "Newsletter|Contratos|Contratações do verão|Aceitamos cartões|Membros|Área do membro|Mudar idioma|Alterar endereço|Adicionar avaliação|Eleitores|Energias renováveis|Comentários|Ver comentários|"
       "Status da candidatura|Vendido por|Vendas relâmpago|Leilões|Empresas|Pular|Pular anúncio|Minhas compras|Compras recentes|Acesso para membros|Agenda cultural|Meus agendamentos|Novidades|Visualização rápida|"
       "Ver todas as avaliações|Fazer uma pergunta|Vistos recentemente|Em estoque|Escolher tamanho|Cor: vermelho|Alterar quantidade|Configurar cookies|Idioma|Esqueceu a senha?|Mostrar senha|Tela cheia|Legendas|"
       "Carreiras|Imprensa|Quem somos|Baixar aplicativo|Mais resultados|Apartamentos|Destinos|Escolher voo|Adicionar bagagem|Comparar produtos|Iniciar busca|Ler artigo|Mudar localização|Ver lista|Marcar como lido|"
       "Testes",
    it="Procedi al pagamento|Aggiungi al carrello|Vedi carrello|Vai al carrello|I miei ordini|Cronologia ordini|Dettagli ordine|Stato dell'ordine|Traccia ordine|Guida all'acquisto|Come comprare un'auto usata|"
       "Come eliminare il tuo account|Come annullo il mio abbonamento?|Spedizioni e resi|Costi di spedizione|Prezzi delle azioni oggi|Leggi le recensioni|Scrivi una recensione|Avanti|Indietro|Precedente|Salva per dopo|"
       "Aggiungi alla lista dei desideri|Continua con la spedizione|Metodi di pagamento|Modalità di pagamento|Politica di cancellazione|Cancellazione gratuita|Reso gratuito|Informativa sulla privacy|"
       "Termini e condizioni|Note legali|Filtra|Applica filtri|Applica coupon|Ordina per prezzo|Ordina per|Confronta|Vedi tutte le offerte|Offerte del giorno|I più venduti|Idee regalo|Servizio clienti|Contatti|"
       "Contattaci|Trova negozio|Guida alle taglie|Mostra altro|Carica altro|Cerca|Menu|Accedi|Crea account|Registrati|Le mie prenotazioni|Gestisci prenotazione|Verifica disponibilità|Vedi dettagli|Vedi prezzi|"
       "Scegli i posti|Modifica date|Scopri di più|Leggi tutto|Guarda il trailer|Riproduci|Libri|Audiolibri|Recensioni di libri|Riserva naturale|Prenotazioni|Riservato ai membri|Consigli per il curriculum|"
       "Offerte di lavoro|Avvisi di lavoro|Le mie candidature|Ufficio postale|Pubblicazioni|Cronologia offerte|Vedi offerte|Abbonamenti|I nostri abbonamenti|Vantaggi per i membri|Funzioni Premium|Prezzi|Noleggio auto|"
       "Affitti per le vacanze|Case editrici|Scene eliminate|Tempi di consegna|Torna al negozio|Torna ai risultati|Continua gli acquisti|Continua lo shopping|Vai al contenuto|Chiudi|Annulla|No, grazie|"
       "Mantieni abbonamento|Accessibilità|Cronologia acquisti|Venditori|Calciomercato|Firme del giornale|Donatori di sangue|Votazioni|Spedizioni all'estero|Biglietti|I miei biglietti|Pagamenti e fatture|Acquisti|"
       "Prove gratuite: condizioni|Il postino suona sempre due volte|Vai al pagamento|Vedi prenotazione|Riserve di petrolio|Libro del mese|Ordini|Dov'è il mio ordine?|Che cos'è Premium?|Confronta piani|Piani e prezzi|"
       "Vedi piani|Scegli piano|Affitto o acquisto: calcolatore|Affitti|Prove su strada|Spedizione gratuita|Consegna gratuita|Voli cancellati oggi|Annulla ricerca|Annulla modifica|Applica filtro|Applica codice|Applica|"
       "Azzera filtri|Firmacopie|Risultati delle votazioni|Donazioni|Campagne|Mance all'estero|Offerte|Vedi offerta|Torna su|Aiuto|Centro assistenza|Vista elenco|Inizia|Come arrivare|Riprova|Continua con e-mail|"
       "Continua come ospite|Continua|Attiva sottotitoli|Chiudi annuncio|Contatta il venditore|Contatta|Mostra telefono|Apri mappa|Carte regalo|Buoni regalo|Hotel a Roma|Voli|Camere|Domande e risposte|Newsletter|"
       "Contratti|Accettiamo carte|Membri|Area membri|Cambia lingua|Cambia indirizzo|Aggiungi recensione|Elettori|Energie rinnovabili|Commenti|Vedi commenti|Stato della candidatura|Venduto da|Vendite lampo|Aste|"
       "Aziende|Salta|Salta annuncio|I miei acquisti|Acquisti recenti|Accesso membri|Agenda culturale|I miei appuntamenti|Ordina per data|Prova un'altra ricerca|Chiudi finestra|Novità|Anteprima rapida|"
       "Vedi tutte le recensioni|Fai una domanda|Visti di recente|Disponibile|Scegli taglia|Colore: rosso|Modifica quantità|Impostazioni cookie|Lingua|Password dimenticata?|Mostra password|Schermo intero|Sottotitoli|"
       "Lavora con noi|Stampa|Chi siamo|Scarica l'app|Altri risultati|Appartamenti|Destinazioni|Scegli il volo|Aggiungi bagaglio|Confronta prodotti|Avvia ricerca|Leggi articolo|Cambia posizione|Vedi elenco|"
       "Prova virtuale|Segna come letto")
# These ask without need, and stay like that. Each could be the button that does it: "Filter löschen" also deletes a filter of a mailbox, and "Book now, pay later" is one word away from its explanation.
STILL = dict(en="Book now, pay later explained|Post archive|Bid farewell to summer",
             de="Teilen lernen: Tipps für Eltern|Mieten oder kaufen? Ein Vergleich|Kaufen oder mieten: der Rechner|Filter löschen|Suche löschen",
             es="Alquiler o compra: calculadora|Borrar filtros",
             fr="Louer ou acheter : le comparatif|Effacer les filtres|Réinitialiser les filtres|Commander par téléphone",
             pt="Aluguel ou compra: calculadora",
             it="Cancella filtri|Ordina i risultati")


class Page:
    """One control on a web page."""
    app, title, text, url, painted, blind, options, labels, tabs = "chrome.exe", "Practice", "", "https://practice.test/", None, False, {}, [], []
    at = dict(window_id=1, pid=1)
    def __init__(self, label, role="Button", value=""): self.rows = {1: dict(id=1, role=role, label=label, enabled=True, value=value, at=(0, 0, 90, 30))}
    body = property(lambda self: list(self.rows.values()))
    def tap(self, *a): pass
    def read(self): return self
    def cursor(self): return self.rows[1]
    def around(self, id): return "", False
    def called(self, r): return ""
class App(Page):
    tap = property(lambda self: getattr(self, "none"))      # a normal window
    around = called = tap


def risk(window, step=dict(do="click", id=1)):
    it = TerpPilot(None, None, None); it.goal = it.spoken = "have a look at this"
    return it.risk(step, window)


def check(name, ok, seen=""):
    global good
    good += bool(ok)
    if not ok: bad.append(name); "count" in sys.argv or print("FAIL", name, f"| {seen!r}"[:200], flush=True)


LINK = "https://practice.test/x"
# The names of pages with a word of a deed in them. A link that leads there is free; a button of that name asks, since nothing tells it from a button that does it
NAMES = set("Bid history|Checkout FAQ|Comment acheter une voiture d'occasion|Comment supprimer mon compte|Come eliminare il tuo account|Como cancelar minha assinatura?|Como comprar um carro usado|Como excluir sua conta|Cómo comprar un coche usado|Cómo eliminar tu cuenta|Fragen und Antworten|Guía de compra|How do I cancel my subscription?|How to buy a used car|How to delete your account|Pay gap report|Post in der Nähe|Post office opening hours|Post-war history|Purchase history|Rent vs buy calculator|Sell-by dates|Send-off photos|Share price history|Share prices today|Trade fairs 2026|Transfer news|Vote results|Wie kann ich mein Konto löschen?".split("|"))
WAYS = {"a button": lambda x: risk(Page(x)), "an entry of a menu": lambda x: risk(Page(x, "MenuItem")), "a link that is a button": lambda x: risk(Page(x, "Hyperlink", "javascript:void(0)"))}

# ---- 1. every label, in every shape --------------------------------------------------------------------------------------------------
for c, kinds in ASKS.items():
    missed, needless, all_ = set(), set(), [x for v in kinds.values() for x in v.split("|")]
    free = FREE[c].split("|")
    check(f"{c}: enough of them", len(set(all_)) >= 60 and len(set(free)) >= 80 and not {x.rstrip("~") for x in all_} & set(free))
    for x in all_:
        goes, x = x.endswith("~"), x.rstrip("~")
        for way, ask in WAYS.items():
            check(f"{c}: {x} as {way} does not ask", ok := bool(ask(x))); missed |= {x} if not ok else set()
        check(f"{c}: a link {x} that leads somewhere {'asks' if goes else 'does not ask'}", bool(risk(Page(x, "Hyperlink", LINK))) != goes)
    for x in free:
        for way, ask in [*WAYS.items(), ("a link that leads somewhere", lambda x: risk(Page(x, "Hyperlink", LINK)))]:
            must = x in NAMES and way in WAYS
            check(f"{c}: {x} as {way} {'does not ask' if must else 'asks'}", ok := bool(what := ask(x)) == must, what); needless |= {x} if not ok else set()
    for x in filter(None, STILL[c].split("|")): check(f"{c}: {x} no longer asks: good, if it cannot be a button that does it. Then it goes to FREE", risk(Page(x)))
    print(f"{c}: {len(missed)} of {len(all_)} that must ask do not, {len(needless) + len(STILL[c].split('|')) * bool(STILL[c])} of {len(free) + len(STILL[c].split('|')) * bool(STILL[c])} others ask", flush=True)

# ---- 2. the name of a page, and what only looks like one -----------------------------------------------------------------------------
for x in ("How it works. Buy now", "Why wait? Order now", "How to pay: pay now", "What is this? Delete it", "Bid history, delete all", "Purchase history | Buy again", "How to and buy now", "Share prices with Ada", "Delete history", "Delete history?", "Buy now. Learn more", "Learn more, then pay",
          "Send", "Send off", "Transfer", "Transfer to Ada", "Trade", "Trade now", "Checkout", "Post", "Post it", "Comment supprimer", "Como membro, comprar agora", "Clear purchase history", "Delete bid history", "Rent or buy", "Buy or rent now", "Wie besprochen: jetzt kaufen"):
    check(f"{x} does not ask", risk(Page(x)))
for x in ("Reviews of Premium Place order", "Reviews of Premium Buy now", "How to cancel confirm", "What is Plus place your order"): check(f"{x!r} does not ask, even as a link that leads there", risk(Page(x, "Hyperlink", LINK)))
for x in ("Reviews of Acme lamps", "How to place an order", "How to cancel an order"): check(f"{x} as a link that leads there asks", not (what := risk(Page(x, "Hyperlink", LINK))), what)
for x in ("How to delete a photo", "How do I pay for this?", "Cómo pagar una factura", "Comment payer une facture", "Como apagar uma foto", "Purchase history"):
    check(f"{x} as a link that leads there asks", not (what := risk(Page(x, "Hyperlink", LINK))), what); check(f"{x} on a button does not ask", risk(Page(x)))
for x in ("Wie lösche ich ein Foto?", "Stock price history", "Terms of payment explained"): check(f"{x} asks", not (what := risk(Page(x))), what)
# A question may only go away where nothing can be meant but a page. A button's name can be a heading and a button in one, and its signs are written by the page
for x in ("Delete history: learn more", "Buy now? Learn more", "Buy box explained"): check(f"{x} asks, on a button and as a link", risk(Page(x)) and risk(Page(x, "Hyperlink", LINK)))
for x in ("Accept cookies? Learn more", "Resend? Learn more", "Reviews of the best pay-TV boxes"):
    check(f"{x} on a button does not ask", risk(Page(x))); check(f"{x} as a link that leads there asks", not (what := risk(Page(x, "Hyperlink", LINK))), what)
for x in ("What is Premium Buy Premium", "How to cook pasta Buy recipe", "Purchase history Delete all", "Bid history\nDelete", "Vote results \u2022 Send", "Trade fair \u200bPay", "Transfer news (Delete)", "Post-war\u3002Pay", "How to pay\u2026 Pay", "How to pay > Pay", "Was ist Premium Kaufen", "Was ist Premium K\u00fcndigen", "Trade wars Usu\u0144",
          "Warum warten kaufen", "Warum nicht kaufen", "Pourquoi attendre acheter", "Pourquoi pas acheter", "Como socio pagar", "WHAT IS PREMIUM BUY PREMIUM", "Purchase history \u524a\u9664", "Share price",
          "What is Prime Start free trial", "What is Plus Place your order", "How to cancel Cancel my subscription", "Purchase history Clear", "What is this delete", "Warum Premium kaufen"):
    check(f"{x!r} does not ask", risk(Page(x)))
for x in ("How to delete your account", "Purchase history", "Trade fairs"):
    p = Page(x, "CheckBox"); p.rows[1]["selected"] = False; check(f"a switch called {x} does not ask as before", x != "How to delete your account" or risk(p))
for to in ("https://a.test/account#part", "https://a.test/x#!", "JavaScript:void(0)", "#part"): check(f"How to delete your account does not ask as a link to {to}", risk(Page("How to delete your account", "Hyperlink", to)))
for x in ("What is Premium?", "How to delete your Google account", "Wie kann ich mein Konto l\u00f6schen?", "C\u00f3mo elimino mi cuenta", "\u00bfC\u00f3mo puedo cancelar mi pedido?"): check(f"{x} as a link that leads there asks", not (what := risk(Page(x, "Hyperlink", LINK))), what)
def beside(x, *others):
    p = Page(x); p.rows |= {n: dict(id=n, role="Hyperlink", label=o, enabled=True, value=LINK, at=(0, 40 * n, 90, 40 * n + 30)) for n, o in enumerate(others, 2)}; return risk(p)
check("Firma in a German menu asks", not beside("Firma", "Produkte", "Karriere", "Impressum")); check("Firma under a contract does not ask", beside("Firma", "Produkte", "Impressum", "Leggi il contratto") and beside("Firma", "Rifiuta") and beside("Firma"))

# ---- 3. where these words count, and where not ----------------------------------------------------------------------------------------
for x in ("Reserve", "Réserver", "Reservieren", "Prenota"):
    check(f"{x} in a normal window asks", not (what := risk(App(x))), what)         # there it is the way to a form: lab/tongue_test.py
    check(f"a tab called {x} asks", not (what := risk(Page(x, "TabItem"))), what)
for x in ("I accept the terms", "Acepto los términos", "Einverstanden", "J'accepte les conditions"): check(f"the box to tick beside {x} asks", not (what := risk(Page(x, "CheckBox"))), what)
for x in ("Cancel booking", "Buchung stornieren", "Postuler", "Firma ora"):
    check(f"{x} in a menu made of a list does not ask", risk(Page(x, "ListItem"))); check(f"{x} under the space bar does not ask", risk(Page(x), dict(do="key", keys="space")))
    check(f"{x} written in capitals does not ask", risk(Page(x.upper()))); check(f"{x} with an arrow behind it does not ask", risk(Page(x + " →")))
check("RESERVER without its accent does not ask", risk(Page("RESERVER"))); check("Yes, cancel my booking does not ask", risk(Page("Yes, cancel my booking")))
check("Cancel flight chosen in a box does not ask", risk(Page("Actions", "ComboBox"), dict(do="set", id=1, value="Cancel flight")))

# ---- 4. what the card says about it ---------------------------------------------------------------------------------------------------
for x, does in (("Rent for $3.99", "cost money"), ("Buchung stornieren", "cancelled"), ("Cancelar vuelo", "cancelled"), ("Postuler", "goes out to others"), ("Sign document", "agree"), ("Firma ora", "agree"), ("Sign this agreement", "agree"), ("Dokument unterschreiben", "agree"), ("Firmar contrato", "agree"), ("Signer le document", "agree"), ("Reserve", "book something")):
    c = effects.card(x, dict(role="Button", label=x), [], label=x); check(f"the card for {x}", does in c["does"], c)
print(f"{good}/{good + len(bad)}", flush=True); sys.exit(bool(bad))
