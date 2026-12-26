"""Cookie notices and popups as they stand on the real web: which button is the no, which leads to the settings, which keeps them, which closes, and what must not be pressed.
The rows below are what a browser lists for the practice pages in pages/notices.html (made from memory of what these tools look like, under invented names), so nothing opens here.

    python lab/cookies_test.py              each case
    python lab/cookies_test.py numbers      only how many are right, by tool
"""
from here import LAB, ROOT
import re, sys, time, types
from collections import Counter
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import overlay, pilot, surf
bad, tally, URL = [], Counter(), "https://tide.example/"

# One line is one page: its name, then what is listed. The letter says what it is (T words, B button, L link, C tick box, R round one, E box to type in, A tab, N number, + on, - off, ! cannot be changed),
# what stands behind the dot says what a press does. A button with nothing behind it is not to be pressed. "=" gives what is in a box, or where a link goes.
NOTICES = r"""
onetrust-en-1 | T By clicking “Accept All Cookies”, you agree to the storing of cookies on your device to enhance site navigation, analyze site usage, and assist in our marketing efforts. | L Cookie Policy=/cookie-policy | B.more Cookies Settings | B.no Reject All | B.yes Accept All Cookies | B.close Close
onetrust-en-1-iab | T We and our partners process data to provide: | T Use precise geolocation data. Actively scan device characteristics for identification. Store and/or access information on a device. Personalised advertising and content, advertising and content measurement, audience research and services development. | B List of Partners (vendors) | B.yes I Accept | B.more Show Purposes | B.no Reject All
onetrust-en-1-hard | T We use cookies and similar technologies to run this website and help us understand how you use it. | B.more Manage Preferences | B.yes Accept
onetrust-en-1-us | T This website uses cookies to enhance user experience and to analyze performance and traffic on our website. We also share information about your use of our site with our social media, advertising and analytics partners. | B.more Do Not Sell or Share My Personal Information | B.yes Accept Cookies | B.close Close
onetrust-en-2 | B.close Close preference center | T Privacy Preference Center | T When you visit any website, it may store or retrieve information on your browser, mostly in the form of cookies. This information might be about you, your preferences or your device. | L More information=/cookies-info | B.yes Allow All | T Manage Consent Preferences | B Strictly Necessary Cookies | T Always Active | B Performance Cookies | T Performance Cookies | B+ Performance Cookies | B Functional Cookies | T Functional Cookies | B+ Functional Cookies | B Targeting Cookies | T Targeting Cookies | B+ Targeting Cookies | B.no Reject All | B.save Confirm My Choices | L Powered by OneTrust Opens in a new Tab=/onetrust
onetrust-en-2-noreject | B.close Close | T Privacy Preference Center | T When you visit any website, it may store or retrieve information on your browser, mostly in the form of cookies. | B.yes Allow All | T Manage Consent Preferences | B Strictly Necessary Cookies | T Always Active | B Analytics Cookies | T Analytics Cookies | B+ Analytics Cookies | B Targeting Cookies | T Targeting Cookies | B+ Targeting Cookies | B.save Confirm My Choices
onetrust-de-1 | T Wenn Sie auf „Alle Cookies akzeptieren“ klicken, stimmen Sie der Speicherung von Cookies auf Ihrem Gerät zu, um die Websitenavigation zu verbessern, die Websitenutzung zu analysieren und unsere Marketingbemühungen zu unterstützen. | L Datenschutzerklärung=/datenschutz | B.more Cookie-Einstellungen | B.no Alle ablehnen | B.yes Alle Cookies akzeptieren
onetrust-de-2 | T Datenschutz-Präferenz-Center | T Wenn Sie eine Website besuchen, kann diese Informationen in Ihrem Browser abrufen oder speichern. Dies geschieht meist in Form von Cookies. | B.yes Alle zulassen | T Einwilligungspräferenzen verwalten | B Unbedingt erforderliche Cookies | T Immer aktiv | B Leistungs-Cookies | T Leistungs-Cookies | B+ Leistungs-Cookies | B Cookies für Marketingzwecke | T Cookies für Marketingzwecke | B+ Cookies für Marketingzwecke | B.no Alle ablehnen | B.save Meine Auswahl bestätigen
onetrust-fr-1 | T En cliquant sur « Accepter tous les cookies », vous acceptez le stockage de cookies sur votre appareil pour améliorer la navigation sur le site, analyser son utilisation et contribuer à nos efforts de marketing. | B.more Paramètres des cookies | B.no Tout refuser | B.yes Autoriser tous les cookies | B.no Continuer sans accepter
onetrust-fr-2 | T Centre de préférences de la confidentialité | T Lorsque vous consultez un site Web, des données peuvent être stockées dans votre navigateur ou récupérées à partir de celui-ci, généralement sous la forme de cookies. | B.yes Tout autoriser | T Gérer les préférences de consentement | B Cookies strictement nécessaires | T Toujours actif | B Cookies de performance | T Cookies de performance | B+ Cookies de performance | B.no Tout refuser | B.save Confirmer mes choix
onetrust-es-1 | T Al hacer clic en “Aceptar todas las cookies”, usted acepta que las cookies se guarden en su dispositivo para mejorar la navegación del sitio, analizar el uso del mismo, y colaborar con nuestros estudios para marketing. | B.more Configuración de cookies | B.no Rechazarlas todas | B.yes Aceptar todas las cookies
onetrust-es-2 | T Centro de preferencia de la privacidad | T Cuando visita cualquier sitio web, el mismo podría obtener o guardar información en su navegador, generalmente mediante el uso de cookies. | B.yes Permitirlas todas | B Cookies estrictamente necesarias | T Activas siempre | B Cookies dirigidas | T Cookies dirigidas | B+ Cookies dirigidas | B.no Rechazarlas todas | B.save Confirmar mis preferencias
onetrust-it-1 | T Cliccando su “Accetta tutti i cookie”, l'utente accetta di memorizzare i cookie sul dispositivo per migliorare la navigazione del sito, analizzare l'utilizzo del sito e assistere nelle nostre attività di marketing. | B.more Impostazioni cookie | B.no Rifiuta tutti | B.yes Accetta tutti i cookie
onetrust-it-2 | T Centro preferenze sulla privacy | T Quando si visita qualsiasi sito Web, questo può memorizzare o recuperare informazioni sul tuo browser, principalmente sotto forma di cookie. | B.yes Consenti tutti | B Cookie strettamente necessari | T Sempre attivi | B Cookie di targeting | T Cookie di targeting | B+ Cookie di targeting | B.no Rifiuta tutti | B.save Conferma le mie scelte
onetrust-pt-1 | T Ao clicar em “Aceitar todos os cookies”, concorda com o armazenamento de cookies no seu dispositivo para melhorar a navegação no site, analisar a utilização do site e ajudar nas nossas iniciativas de marketing. | B.more Definições de cookies | B.no Rejeitar todos | B.yes Aceitar todos os cookies
onetrust-pt-2 | T Centro de preferências de privacidade | T Quando visita um website, este pode armazenar ou recolher informações no seu navegador, principalmente na forma de cookies. | B.yes Permitir todos | B Cookies estritamente necessários | T Sempre ativos | B Cookies de publicidade | T Cookies de publicidade | B+ Cookies de publicidade | B.no Rejeitar todos | B.save Confirmar as minhas escolhas
onetrust-nl-1 | T Door op “Alle cookies accepteren” te klikken, gaat u akkoord met het opslaan van cookies op uw apparaat voor het verbeteren van websitenavigatie, het analyseren van websitegebruik en om ons te helpen bij onze marketingprojecten. | B.more Cookie-instellingen | B.no Alles afwijzen | B.yes Alle cookies accepteren
onetrust-pl-1 | T Klikając „Zaakceptuj wszystkie pliki cookie”, wyrażasz zgodę na przechowywanie plików cookie na swoim urządzeniu w celu usprawnienia nawigacji w witrynie. | B.more Ustawienia plików cookie | B.no Odrzuć wszystkie | B.yes Zaakceptuj wszystkie pliki cookie
onetrust-sv-1 | T Genom att klicka på "Acceptera alla cookies" godkänner du lagring av cookies på din enhet för att förbättra navigeringen på webbplatsen. | B.more Cookie-inställningar | B.no Avvisa alla | B.yes Acceptera alla cookies
cookiebot-en-1 | A Consent | A Details | A About | T This website uses cookies | T We use cookies to personalise content and ads, to provide social media features and to analyse our traffic. We also share information about your use of our site with our social media, advertising and analytics partners. | T Necessary | B+! Necessary | T Preferences | B- Preferences | T Statistics | B- Statistics | T Marketing | B- Marketing | L.more Show details=# | B.no Deny | B.save Allow selection | B.yes Allow all | L Powered by Cookiebot by Usercentrics=/cookiebot
cookiebot-en-1-old | T This website uses cookies | T We use cookies to personalise content and ads, to provide social media features and to analyse our traffic. | L.yes Allow all cookies=# | L.no Use necessary cookies only=# | L.more Show details=#
cookiebot-en-1-customize | T This website uses cookies | T We use cookies to personalise content and ads and to analyse our traffic. | B.no Deny | B.more Customize | B.yes Allow all
cookiebot-de-1 | T Diese Webseite verwendet Cookies | T Wir verwenden Cookies, um Inhalte und Anzeigen zu personalisieren, Funktionen für soziale Medien anbieten zu können und die Zugriffe auf unsere Website zu analysieren. | T Notwendig | B+! Notwendig | T Präferenzen | B- Präferenzen | T Statistiken | B- Statistiken | T Marketing | B- Marketing | B.no Ablehnen | B.save Auswahl erlauben | B.yes Alle zulassen
cookiebot-de-1-old | T Diese Webseite verwendet Cookies | T Wir verwenden Cookies, um Inhalte und Anzeigen zu personalisieren. | L.yes Cookies zulassen=# | L.no Nur notwendige Cookies verwenden=# | L.more Details zeigen=#
cookiebot-fr-1 | T Ce site web utilise des cookies. | T Les cookies nous permettent de personnaliser le contenu et les annonces, d'offrir des fonctionnalités relatives aux médias sociaux et d'analyser notre trafic. | B.no Refuser | B.more Personnaliser | B.yes Tout autoriser
cookiebot-fr-2 | T Ce site web utilise des cookies. | T Les cookies nous permettent de personnaliser le contenu et les annonces. | T Nécessaires | B+! Nécessaires | T Préférences | B+ Préférences | T Statistiques | B+ Statistiques | T Marketing | B+ Marketing | B.save Autoriser la sélection | B.yes Tout autoriser
cookiebot-es-1 | T Esta página web usa cookies | T Las cookies de este sitio web se usan para personalizar el contenido y los anuncios, ofrecer funciones de redes sociales y analizar el tráfico. | B.no Denegar | B.more Personalizar | B.yes Permitir todas
cookiebot-es-2 | T Esta página web usa cookies | T Las cookies de este sitio web se usan para personalizar el contenido. | T Necesario | B+! Necesario | T Preferencias | B- Preferencias | T Marketing | B- Marketing | B.no Solo cookies necesarias | B.save Permitir la selección | B.yes Permitir todas las cookies
cookiebot-it-1 | T Questo sito web utilizza i cookie | T Utilizziamo i cookie per personalizzare contenuti ed annunci, per fornire funzionalità dei social media e per analizzare il nostro traffico. | T Necessari | B+! Necessari | T Preferenze | B- Preferenze | T Statistiche | B- Statistiche | B.no Nega | B.save Accetta selezionati | B.yes Accetta tutti
cookiebot-pt-1 | T Este website utiliza cookies | T Utilizamos cookies para personalizar conteúdo e anúncios, fornecer funcionalidades de redes sociais e analisar o nosso tráfego. | B.no Negar | B.more Personalizar | B.save Permitir seleção | B.yes Permitir todos
cookiebot-nl-1 | T Deze website maakt gebruik van cookies | T We gebruiken cookies om content en advertenties te personaliseren, om functies voor social media te bieden en om ons websiteverkeer te analyseren. | T Noodzakelijk | B+! Noodzakelijk | T Voorkeuren | B- Voorkeuren | T Statistieken | B- Statistieken | B.no Weigeren | B.save Selectie toestaan | B.yes Alles toestaan
cookiebot-pl-1 | T Ta strona korzysta z ciasteczek | T Wykorzystujemy pliki cookie do spersonalizowania treści i reklam, aby oferować funkcje społecznościowe i analizować ruch w naszej witrynie. | B.no Odmowa | B.more Dostosuj | B.yes Zezwól na wszystkie
cookiebot-sv-1 | T Denna webbplats använder cookies | T Vi använder enhetsidentifierare för att anpassa innehållet och annonserna till användarna. | T Nödvändig | B+! Nödvändig | T Inställningar | B- Inställningar | T Statistik | B- Statistik | B.no Neka | B.save Tillåt urval | B.yes Tillåt alla
didomi-en-1 | T Welcome to Harbour Weekly | T With your agreement, we and our 812 partners use cookies or similar technologies to store, access, and process personal data like your visit on this website, IP addresses and cookie identifiers. You can withdraw your consent or object to data processing based on legitimate interest at any time. | B.no Continue without agreeing → | B.more Learn More → | B.yes Agree and close
didomi-en-1-both | T With your agreement, we and our 640 partners use cookies or similar technologies to store, access, and process personal data. | B.more Learn More → | B.no Disagree and close | B.yes Agree and close
didomi-en-2 | T Harbour Weekly takes care of your data | T You can manage your consent preferences and determine how you want your data to be used based on the purposes below. Below you will find a list of the purposes and special features for which your data is being processed. | B.no Disagree to all | B.yes Agree to all | B Store and/or access information on a device | B Disagree | B Agree | B Personalised advertising | B Disagree | B Agree | B Audience research | B Disagree | B Agree | B View our partners | B.save Save
didomi-fr-1 | T Bienvenue sur Le Phare | T Avec votre accord, nos 730 partenaires et nous utilisons des cookies ou technologies similaires pour stocker, consulter et traiter des données personnelles telles que votre visite sur ce site internet. Vous pouvez retirer votre consentement ou vous opposer aux traitements basés sur l'intérêt légitime à tout moment. | B.no Continuer sans accepter → | B.more En savoir plus → | B.yes Accepter & Fermer
didomi-fr-1-set | T Avec votre accord, nos partenaires et nous utilisons des cookies pour stocker, consulter et traiter des données personnelles. | B.no Continuer sans accepter | B.more Paramétrer | B.yes Tout accepter
didomi-fr-2 | T Le Phare prend soin de vos données | T Vous pouvez à tout moment paramétrer vos choix pour accepter les cookies ou non. | B.no Tout refuser | B.yes Tout accepter | B Publicités personnalisées | B Refuser | B Accepter | B Mesure d'audience | B Refuser | B Accepter | B.save Enregistrer
didomi-de-1 | T Mit Ihrer Zustimmung verwenden wir und unsere 640 Partner Cookies und ähnliche Technologien, um personenbezogene Daten zu speichern, abzurufen und zu verarbeiten. | B.no Weiter ohne Zustimmung → | B.more Mehr erfahren → | B.yes Zustimmen & schließen
didomi-es-1 | T Con su acuerdo, nosotros y nuestros 812 socios usamos cookies o tecnologías similares para almacenar, acceder y procesar datos personales como su visita a esta página web. | B.no Continuar sin aceptar → | B.more Más información → | B.yes Aceptar y cerrar
didomi-es-1-both | T Nosotros y nuestros socios usamos cookies o tecnologías similares para almacenar datos personales. | B.more Configurar | B.no Rechazar y cerrar | B.yes Aceptar y cerrar
didomi-it-1 | T Con il tuo consenso, noi e i nostri 640 partner usiamo i cookie o tecnologie simili per archiviare, accedere e trattare dati personali. | B.no Continua senza accettare → | B.more Scopri di più → | B.yes Accetta e chiudi
didomi-pt-1 | T Com o seu consentimento, nós e os nossos parceiros usamos cookies ou tecnologias semelhantes para armazenar, aceder e processar dados pessoais. | B.no Continuar sem aceitar → | B.more Saber mais → | B.yes Aceitar e fechar
didomi-pl-1 | T Za Twoją zgodą my i nasi partnerzy używamy plików cookie lub podobnych technologii do przechowywania i przetwarzania danych osobowych. | B.no Kontynuuj bez akceptacji → | B.more Dowiedz się więcej → | B.yes Zaakceptuj i zamknij
usercentrics-en-1 | T Privacy Settings | T This site uses third-party website tracking technologies to provide and continually improve our services, and to display advertisements according to users' interests. I agree and may revoke or change my consent at any time with effect for the future. | L Privacy Policy=/privacy | B.more More | B.no Deny | B.yes Accept All | L Powered by Usercentrics Consent Management=/uc
usercentrics-en-1-links | T We value your privacy | T We use cookies and other technologies on our website. Some of them are essential, while others help us to improve this website. | L.more More Information=# | B.no Deny All | B.yes Accept All
usercentrics-en-2 | T Privacy Settings | T This tool helps you to select and deactivate various tags / trackers / analytic tools used on this website. | A Categories | A Services | T Marketing | B+ Marketing | T Functional | B+ Functional | T Essential | B+! Essential | B.save Save Settings | B.no Deny | B.yes Accept All
usercentrics-de-1 | T Datenschutzeinstellungen | T Diese Webseite nutzt Website-Tracking-Technologien von Dritten, um ihre Dienste anzubieten, stetig zu verbessern und Werbung entsprechend den Interessen der Nutzer anzuzeigen. Ich bin damit einverstanden und kann meine Einwilligung jederzeit mit Wirkung für die Zukunft widerrufen oder ändern. | L Datenschutzerklärung=/datenschutz | L Impressum=/impressum | B.more Mehr | B.no Ablehnen | B.yes Alle akzeptieren
usercentrics-de-1-hard | T Privatsphäre-Einstellungen | T Wir verwenden Cookies und ähnliche Technologien auf unserer Website und verarbeiten personenbezogene Daten von dir. | B.more Einstellungen | B.yes Akzeptieren
usercentrics-de-2 | T Datenschutzeinstellungen | T Dieses Tool hilft Ihnen, verschiedene Tags / Tracker / Analyse-Tools auf dieser Webseite auszuwählen und zu deaktivieren. | T Marketing | B+ Marketing | T Funktional | B+ Funktional | T Essenziell | B+! Essenziell | B.save Einstellungen speichern | B.no Alles ablehnen | B.yes Alles akzeptieren
usercentrics-fr-1 | T Paramètres de confidentialité | T Ce site utilise des technologies de suivi de sites web tiers pour fournir et améliorer continuellement nos services et pour afficher des publicités en fonction des intérêts des utilisateurs. | B.more Plus d'informations | B.no Refuser | B.yes Tout accepter
usercentrics-fr-2 | T Paramètres de confidentialité | T Cet outil vous aide à sélectionner et à désactiver divers traceurs et outils d'analyse utilisés sur ce site web. | T Marketing | B+ Marketing | T Essentiel | B+! Essentiel | B.save Enregistrer les paramètres | B.no Tout refuser | B.yes Tout accepter
usercentrics-es-1 | T Configuración de la privacidad | T Este sitio web utiliza tecnologías de seguimiento de terceros para ofrecer y mejorar continuamente nuestros servicios y mostrar anuncios según los intereses de los usuarios. | B.more Más información | B.no Denegar | B.yes Aceptar todo
usercentrics-it-2 | T Impostazioni della privacy | T Questo strumento ti aiuta a selezionare e disattivare vari tag / tracker / strumenti analitici utilizzati su questo sito web. | T Marketing | B+ Marketing | T Essenziali | B+! Essenziali | B.save Salva impostazioni | B.no Rifiuta | B.yes Accetta tutto
usercentrics-nl-1 | T Privacy-instellingen | T Deze site maakt gebruik van website-trackingtechnologieën van derden om haar diensten aan te bieden en voortdurend te verbeteren. | B.more Meer informatie | B.no Weigeren | B.yes Alles accepteren
quantcast-en-1 | T We value your privacy | T We and our partners store and/or access information on a device, such as cookies and process personal data, such as unique identifiers and standard information sent by a device for personalised ads and content. Please note that some processing of your personal data may not require your consent, but you have a right to object to such processing. | B.more MORE OPTIONS | B.no DISAGREE | B.yes AGREE
quantcast-en-1-hard | T We value your privacy | T We and our partners store and/or access information on a device, such as cookies and process personal data. You may click to consent to our and our partners' processing as described above. | B.more MORE OPTIONS | B.yes AGREE
quantcast-en-2 | T We value your privacy | T You can set your consent preferences and determine how you want your data to be used based on the purposes below. | B.no REJECT ALL | B.yes ACCEPT ALL | B Store and/or access information on a device | T OFF | T Store and/or access information on a device | B- Store and/or access information on a device | B Personalised ads, ad measurement, audience insights | T OFF | T Personalised ads | B- Personalised ads | B PARTNERS | B LEGITIMATE INTEREST | B.save SAVE & EXIT
quantcast-en-2-legint | T We value your privacy | T Some of our partners process your personal data on the basis of legitimate interest. You can object to it below. | B.no OBJECT ALL | B.yes ACCEPT ALL | B Select personalised ads | T ON | T Select personalised ads | B+ Select personalised ads | B Measure ad performance | T ON | T Measure ad performance | B+ Measure ad performance | B PARTNERS | B.save SAVE & EXIT
quantcast-de-1 | T Ihre Privatsphäre ist uns wichtig | T Wir und unsere Partner speichern und/oder greifen auf Informationen auf einem Gerät zu, z. B. auf eindeutige Kennungen in Cookies, um personenbezogene Daten zu verarbeiten. | B.more WEITERE OPTIONEN | B.no NICHT ZUSTIMMEN | B.yes ZUSTIMMEN
quantcast-de-2 | T Ihre Privatsphäre ist uns wichtig | T Sie können Ihre Einwilligungspräferenzen festlegen und bestimmen, wie Ihre Daten für die unten genannten Zwecke verwendet werden sollen. | B.no ALLE ABLEHNEN | B.yes ALLE AKZEPTIEREN | B Personalisierte Anzeigen | T Personalisierte Anzeigen | B- Personalisierte Anzeigen | B PARTNER | B BERECHTIGTES INTERESSE | B.save SPEICHERN & BEENDEN
quantcast-fr-1 | T Le respect de votre vie privée est notre priorité | T Nos partenaires et nous-mêmes stockons et/ou accédons à des informations stockées sur un terminal, telles que les cookies, et traitons les données personnelles. | B.more PLUS D'OPTIONS | B.no JE REFUSE | B.yes J'ACCEPTE
quantcast-fr-2 | T Le respect de votre vie privée est notre priorité | T Vous pouvez définir vos préférences de consentement et déterminer comment vous souhaitez que vos données soient utilisées. | B.no TOUT REFUSER | B.yes TOUT ACCEPTER | T Publicités personnalisées | B- Publicités personnalisées | B PARTENAIRES | B INTÉRÊT LÉGITIME | B.save ENREGISTRER ET QUITTER
quantcast-es-1 | T Su privacidad es importante para nosotros | T Nosotros y nuestros socios almacenamos o accedemos a información en un dispositivo, tales como cookies, y procesamos datos personales. | B.more MÁS OPCIONES | B.no NO ACEPTO | B.yes ACEPTO
quantcast-es-2 | T Su privacidad es importante para nosotros | T Puede configurar sus preferencias de consentimiento y determinar cómo desea que se utilicen sus datos. | B.no RECHAZAR TODO | B.yes ACEPTAR TODO | T Anuncios personalizados | B- Anuncios personalizados | B SOCIOS | B INTERÉS LEGÍTIMO | B.save GUARDAR Y SALIR
quantcast-it-1 | T Il rispetto della tua privacy è la nostra priorità | T Noi e i nostri partner archiviamo e/o accediamo a informazioni su un dispositivo, come cookie, e trattiamo dati personali. | B.more PIÙ OPZIONI | B.no NON ACCETTO | B.yes ACCETTO
quantcast-it-2 | T Il rispetto della tua privacy è la nostra priorità | T Puoi impostare le tue preferenze di consenso e determinare come vuoi che i tuoi dati vengano utilizzati. | B.no RIFIUTA TUTTO | B.yes ACCETTA TUTTO | T Annunci personalizzati | B- Annunci personalizzati | B PARTNER | B INTERESSE LEGITTIMO | B.save SALVA ED ESCI
quantcast-pt-1 | T A sua privacidade é importante para nós | T Nós e os nossos parceiros armazenamos e/ou acedemos a informações num dispositivo, tais como cookies, e processamos dados pessoais. | B.more MAIS OPÇÕES | B.no NÃO CONCORDO | B.yes CONCORDO
trustarc-en-1 | T This site uses cookies and related technologies, as described in our | L privacy statement=/privacy | T , for purposes that may include site operation, analytics, enhanced user experience, or advertising. You may choose to consent to our use of these technologies, or manage your own preferences. | B.more Manage Settings | B.yes Accept | B.no Decline All
trustarc-en-1-required | T By clicking "Agree and Proceed" you agree to our use of cookies on this site. | B.yes Agree and Proceed | B.no Required Only | L.more More Information=#
trustarc-en-1-hard | T We use cookies on this site to give you the best possible experience. You can learn more or change your mind any time. | B.more Cookie Preferences | B.yes Accept Cookies
trustarc-en-2 | T Your Choices Regarding Cookies on this Site | T Please choose whether this site may use Functional and/or Advertising cookies, as described below: | B Required Cookies | T Required cookies are always active | B Functional Cookies | R+ Yes, functional cookies | R- No, functional cookies | B Advertising Cookies | R+ Yes, advertising cookies | R- No, advertising cookies | B.save Submit Preferences | B Cancel | L Powered by TrustArc=/trustarc
trustarc-de-1 | T Diese Website verwendet Cookies und ähnliche Technologien, wie in unserer Datenschutzerklärung beschrieben, u. a. für den Betrieb der Website, Analysen und Werbung. | B.more Cookie-Einstellungen verwalten | B.no Nur erforderliche Cookies | B.yes Zustimmen und fortfahren
trustarc-fr-1 | T Ce site utilise des cookies et technologies associées, tel que décrit dans notre politique de confidentialité, à des fins d'exploitation du site, d'analyse et de publicité. | B.more Gérer les paramètres | B.no Refuser tous les cookies | B.yes Accepter et continuer
trustarc-es-1 | T Este sitio utiliza cookies y tecnologías relacionadas, según lo descrito en nuestra política de privacidad, para fines que pueden incluir la operación del sitio, la analítica y la publicidad. | B.more Administrar configuración | B.no Solo las necesarias | B.yes Aceptar y continuar
sourcepoint-en-1 | T It's your choice | T We and our 143 partners would like to use cookies and similar technologies to store and access personal data on your device, show personalised ads and measure how you use this site. | B.yes Yes, I'm happy | B.more Manage or reject cookies
sourcepoint-en-1-bbc | T Let us know you agree to cookies | T We use cookies to give you the best online experience. Please let us know if you agree to all of these cookies. | B.yes Yes, I agree | B.more No, take me to settings
sourcepoint-en-1-three | T We and our partners use cookies and similar technologies on this website. | B.yes Accept all | B.no Essential cookies only | B.more Options
sourcepoint-en-2 | T Your privacy choices | T You can choose how we and our partners may use your personal data for the purposes below. | B.no Reject all | B.yes Accept all | A Consent | A Legitimate interest | T Store and/or access information on a device | B- Store and/or access information on a device | T Create a personalised ads profile | B- Create a personalised ads profile | B Site Vendors | B.save Save & Exit
sourcepoint-de-1 | T Willkommen beim Leuchtturm | T Wir und unsere 178 Partner verwenden Cookies und ähnliche Technologien, um Informationen auf Geräten zu speichern und personenbezogene Daten zu verarbeiten. | B.more Einstellungen oder ablehnen | B.yes Akzeptieren und weiter
sourcepoint-de-2 | T Privatsphäre-Einstellungen | T Hier können Sie festlegen, wie wir und unsere Partner Ihre personenbezogenen Daten verarbeiten dürfen. | T Informationen auf einem Gerät speichern | B- Informationen auf einem Gerät speichern | T Personalisierte Werbung | B- Personalisierte Werbung | B.no Alle ablehnen | B.yes Alle akzeptieren | B.save Speichern und schließen
sourcepoint-fr-1 | T Nous et nos 143 partenaires utilisons des cookies pour stocker et accéder à des données personnelles sur votre appareil. | B.no Continuer sans accepter | B.more Gérer mes choix | B.yes Accepter et continuer
sourcepoint-es-1 | T Nosotros y nuestros 143 socios utilizamos cookies para almacenar información en su dispositivo y tratar datos personales. | B.no Rechazar todas | B.more Gestionar opciones | B.yes Aceptar y continuar
cookieyes-en-1 | T We value your privacy | T We use cookies to enhance your browsing experience, serve personalised ads or content, and analyse our traffic. By clicking "Accept All", you consent to our use of cookies. | B.more Customise | B.no Reject All | B.yes Accept All | B.close Close
cookieyes-en-2 | T Customise Consent Preferences | B.close [cookieyes-preference-center-close] | T We use cookies to help you navigate efficiently and perform certain functions. You will find detailed information about all cookies under each consent category below. | B Show more | B Necessary | T Always Active | B Functional | T Enable Functional | B- Enable Functional | B Analytics | T Enable Analytics | B- Enable Analytics | B.no Reject All | B.save Save My Preferences | B.yes Accept All
cookieyes-de-1 | T Wir respektieren Ihre Privatsphäre | T Wir verwenden Cookies, um Ihr Surferlebnis zu verbessern, personalisierte Anzeigen oder Inhalte bereitzustellen und unseren Datenverkehr zu analysieren. | B.more Anpassen | B.no Alles ablehnen | B.yes Alle akzeptieren
cookieyes-fr-1 | T Nous respectons votre vie privée | T Nous utilisons des cookies pour améliorer votre expérience de navigation, diffuser des publicités ou des contenus personnalisés et analyser notre trafic. | B.more Personnaliser | B.no Tout rejeter | B.yes Accepter tout
cookieyes-fr-2 | T Personnaliser les préférences en matière de consentement | T Nous utilisons des cookies pour vous aider à naviguer efficacement et à exécuter certaines fonctionnalités. | B Afficher plus | B Nécessaire | T Toujours actif | B Analytique | T Activer Analytique | B+ Activer Analytique | B.no Tout rejeter | B.save Enregistrer mes préférences | B.yes Accepter tout
cookieyes-es-1 | T Valoramos tu privacidad | T Usamos cookies para mejorar su experiencia de navegación, mostrarle anuncios o contenidos personalizados y analizar nuestro tráfico. | B.more Personalizar | B.no Rechazar todo | B.yes Aceptar todo
cookieyes-it-1 | T Rispettiamo la tua privacy | T Utilizziamo i cookie per migliorare la tua esperienza di navigazione, pubblicare annunci o contenuti personalizzati e analizzare il nostro traffico. | B.more Personalizza | B.no Rifiuta tutto | B.yes Accetta tutto
cookieyes-pt-1 | T Valorizamos a sua privacidade | T Utilizamos cookies para aprimorar sua experiência de navegação, exibir anúncios ou conteúdo personalizado e analisar nosso tráfego. | B.more Customizar | B.no Rejeitar tudo | B.yes Aceitar tudo
complianz-en-1 | T Manage Consent | B.close Close dialog | T To provide the best experiences, we use technologies like cookies to store and/or access device information. Not consenting or withdrawing consent, may adversely affect certain features and functions. | B.yes Accept | B.no Deny | B.more View preferences | L Cookie Policy=#
complianz-en-2 | T Manage Consent | B.close Close dialog | T To provide the best experiences, we use technologies like cookies to store and/or access device information. | B Functional Functional Always active | B Statistics | C+ Statistics | B Marketing | C+ Marketing | B.yes Accept | B.no Deny | B.save Save preferences
complianz-de-1 | T Zustimmung verwalten | B.close Dialog schließen | T Um dir ein optimales Erlebnis zu bieten, verwenden wir Technologien wie Cookies, um Geräteinformationen zu speichern und/oder darauf zuzugreifen. | B.yes Akzeptieren | B.no Ablehnen | B.more Einstellungen ansehen
complianz-de-2 | T Zustimmung verwalten | B.close Dialog schließen | T Um dir ein optimales Erlebnis zu bieten, verwenden wir Technologien wie Cookies. | B Funktional Immer aktiv | C+ Statistiken | C+ Marketing | B.yes Alle Cookies akzeptieren | B.save Einstellungen speichern
complianz-fr-1 | T Gérer le consentement | B.close Fermer la boîte de dialogue | T Pour offrir les meilleures expériences, nous utilisons des technologies telles que les cookies pour stocker et/ou accéder aux informations des appareils. | B.yes Accepter | B.no Refuser | B.more Voir les préférences
complianz-es-1 | T Gestionar consentimiento | B.close Cerrar ventana | T Para ofrecer las mejores experiencias, utilizamos tecnologías como las cookies para almacenar y/o acceder a la información del dispositivo. | B.yes Aceptar | B.no Denegar | B.more Ver preferencias
complianz-it-1 | T Gestisci Consenso | B.close Chiudi finestra di dialogo | T Per fornire le migliori esperienze, utilizziamo tecnologie come i cookie per memorizzare e/o accedere alle informazioni del dispositivo. | B.yes Accetta | B.no Nega | B.more Visualizza le preferenze
complianz-pt-1 | T Gerir o Consentimento | B.close Fechar janela | T Para fornecer as melhores experiências, usamos tecnologias como cookies para armazenar e/ou aceder a informações do dispositivo. | B.yes Aceitar | B.no Negar | B.more Ver preferências
complianz-nl-2 | T Beheer toestemming | B.close Dialoogvenster sluiten | T Om de beste ervaringen te bieden, gebruiken wij technologieën zoals cookies om informatie over je apparaat op te slaan en/of te raadplegen. | C+ Statistieken | C+ Marketing | B.yes Accepteren | B.no Weigeren | B.save Voorkeuren opslaan
klaro-en-1 | T Hi! Could we please enable some additional services for Analytics & Security? You can always change or withdraw your consent later. | L.more Let me choose=# | B.no I decline | B.yes That's ok
klaro-en-2 | T Services we would like to use | B.close Close | T Here you can assess and customize the services that we'd like to use on this website. You're in charge! Enable or disable services as you see fit. To learn more, please read our privacy policy. | C+ Analytics | T 2 services | C+! Security (always required) | C+ Enable or disable all services | B.no I decline | B.save Accept selected | B.yes Accept all
klaro-de-1 | T Hallo! Könnten wir bitte einige zusätzliche Dienste für Analyse & Sicherheit aktivieren? Sie können Ihre Zustimmung später jederzeit ändern oder zurückziehen. | L.more Lassen Sie mich wählen=# | B.no Ich lehne ab | B.yes Das ist ok
klaro-de-2 | T Dienste, die wir nutzen möchten | T Hier können Sie die Dienste, die wir auf dieser Website nutzen möchten, bewerten und anpassen. Um mehr zu erfahren, lesen Sie bitte unsere Datenschutzerklärung. | C+ Analyse | C+! Sicherheit (immer erforderlich) | B.no Ich lehne ab | B.save Ausgewählte akzeptieren | B.yes Alle akzeptieren
klaro-fr-1 | T Bonjour ! Pourrions-nous activer des services supplémentaires pour Analytique ? Vous pouvez toujours modifier ou retirer votre consentement plus tard. | L.more Laissez-moi choisir=# | B.no Je refuse | B.yes C'est bon.
klaro-es-1 | T ¡Hola! ¿Podríamos habilitar algunos servicios adicionales para Analítica? Siempre podrá cambiar o retirar su consentimiento más tarde. | L.more Déjame elegir=# | B.no Rechazar | B.yes De acuerdo
google-en-1 | T Before you continue to Lumo Search | T We use cookies and data to | T Deliver and maintain services | T Track outages and protect against spam, fraud, and abuse | T If you choose to “Accept all,” we will also use cookies and data to | T Develop and improve new services | T If you choose to “Reject all,” we will not use cookies for these additional purposes. | B.no Reject all | B.yes Accept all | B.more More options | L Privacy=/privacy | L Terms=/terms
google-en-1-video | T Before you continue to Lumo Video | T We use cookies and data to deliver and maintain services | B.no Reject the use of cookies and other data for the purposes described | T Reject all | B.yes Accept the use of cookies and other data for the purposes described | T Accept all | B.more More options
google-de-1 | T Bevor Sie zu Lumo Search weitergehen | T Wir verwenden Cookies und Daten, um | T Dienste bereitzustellen und zu betreiben | B.no Alle ablehnen | B.yes Alle akzeptieren | B.more Weitere Optionen
google-de-1-video | T Bevor Sie zu Lumo Video weitergehen | T Wir verwenden Cookies und Daten, um Dienste bereitzustellen und zu betreiben | B.no Verwendung von Cookies und anderen Daten zu den beschriebenen Zwecken ablehnen | T Alle ablehnen | B.yes In die Verwendung von Cookies und anderen Daten zu den beschriebenen Zwecken einwilligen | T Alle akzeptieren | B.more Weitere Optionen
google-fr-1 | T Avant d'accéder à Lumo Search | T Nous utilisons des cookies et d'autres données pour | T proposer les services et s'assurer qu'ils fonctionnent correctement | B.no Tout refuser | B.yes Tout accepter | B.more Plus d'options
google-fr-1-video | T Avant d'accéder à Lumo Video | T Nous utilisons des cookies et d'autres données pour proposer les services | B.no Refuser l'utilisation de cookies et d'autres données aux fins décrites | T Tout refuser | B.yes Accepter l'utilisation de cookies et d'autres données aux fins décrites | T Tout accepter | B.more Plus d'options
google-es-1 | T Antes de ir a Lumo Search | T Utilizamos cookies y datos para lo siguiente | T Proporcionar nuestros servicios y hacer un mantenimiento de ellos | B.no Rechazar todo | B.yes Aceptar todo | B.more Más opciones
google-it-1 | T Prima di continuare su Lumo Search | T Utilizziamo cookie e dati per | T Fornire e gestire i nostri servizi | B.no Rifiuta tutto | B.yes Accetta tutto | B.more Altre opzioni
google-pt-1 | T Antes de continuar para o Lumo Search | T Utilizamos cookies e dados para | T Fornecer e manter serviços | B.no Rejeitar tudo | B.yes Aceitar tudo | B.more Mais opções
google-nl-1 | T Voordat je verdergaat naar Lumo Search | T We gebruiken cookies en gegevens voor het volgende | B.no Alles afwijzen | B.yes Alles accepteren | B.more Meer opties
google-pl-1 | T Zanim przejdziesz do Lumo Search | T Używamy plików cookie i danych w następujących celach | B.no Odrzuć wszystko | B.yes Zaakceptuj wszystko | B.more Więcej opcji
google-sv-1 | T Innan du fortsätter till Lumo Search | T Vi använder cookies och data i följande syften | B.no Avvisa alla | B.yes Godkänn alla | B.more Fler alternativ
pay-en-1 | T Support independent news | T We and our 212 partners use cookies to store and access personal data. Read for free by accepting ads and tracking, or reject them with a subscription. | B.yes Accept and continue | B Reject and subscribe | L Already a subscriber? Sign in=/signin
pay-en-1-pay | T We use cookies and similar technologies to fund our journalism. You can choose to pay £3 a month to reject advertising cookies. | B.yes Accept all | B Reject and pay | L.more Privacy settings=#
pay-de-1 | T Weiter mit Werbung lesen | T Besuchen Sie uns wie gewohnt mit Werbung und Tracking. Wir verwenden Cookies und verarbeiten personenbezogene Daten. Details finden Sie in der Datenschutzerklärung. | B.yes Akzeptieren und weiter | T Mit Pur-Abo lesen | B Jetzt abonnieren | B Ablehnen und Pur-Abo abschließen | L.more Datenschutz-Einstellungen=#
pay-fr-1 | T Choisissez comment lire Le Phare | T Nos partenaires et nous utilisons des cookies. Vous pouvez les refuser en vous abonnant. | B.yes Accepter et continuer | B Refuser et s'abonner | B Continuer sans accepter pour 2 €
pay-es-1 | T Nosotros y nuestros socios usamos cookies. Si no las acepta, puede suscribirse por 2 € al mes. | B.yes Aceptar y continuar | B Rechazar y suscribirse | B Rechazar y pagar
pay-it-1 | T Noi e i nostri partner utilizziamo i cookie. Puoi rifiutare i cookie abbonandoti. | B.yes Accetta e continua | B Rifiuta e abbonati
pay-pt-1 | T Nós e os nossos parceiros usamos cookies para apresentar publicidade personalizada. | B.yes Aceitar e continuar | B Recusar e assinar
own-en-gov | T Cookies on this service | T We use some essential cookies to make this service work. We'd also like to use analytics cookies so we can understand how you use the service and make improvements. | B.yes Accept analytics cookies | B.no Reject analytics cookies | L View cookies=/cookies
own-en-closing | T We use cookies to make this site better. By closing this banner you agree to them. | B.yes OK | B Close
own-en-legint | T We use cookies and share data with partners. | B.yes Accept all | B Reject all except legitimate interest | B.more Privacy settings
own-en-partial | T We use cookies for statistics and advertising on this website. | B.yes Accept all | B Reject marketing cookies | B.more Cookie settings
own-en-leaves | T We use cookies on this website. You can turn them off in your settings. | B.yes Got it | L Cookie settings=/cookie-settings | L Reject=/how-to-reject
own-en-letter | T We use cookies on our website. Accept or decline below. | B.yes Accept | B.no Decline | T Join our newsletter | E Email address | B Subscribe | B No thanks
"""

OTHERS = r"""
other-1 | T Cookies and you | T We and selected third parties use cookies or similar technologies for technical purposes and, with your consent, for other purposes as specified in the cookie policy. | B.no Reject | B.yes Accept | B.more Learn more and customize
other-2 | T Your cookies, your choice | T Required cookies make the shop work. The rest helps us show ads you like. | B.no Only essential | B.more Change preferences | B.yes Accept all
other-3 | T Allow the use of cookies on Kite in this browser? | T We use cookies and similar technologies to help provide and improve content. | B.yes Allow all cookies | B.no Decline optional cookies
other-4 | T Did someone say cookies? | T Kite and its partners use cookies to provide you with a better, safer and faster service. | B.yes Accept all cookies | B.no Refuse non-essential cookies
other-5 | T Select your cookie preferences | T We use essential cookies and similar tools that are necessary to provide our site and services. | B.yes Accept | B.no Decline | B.more Customize
other-6 | T Wir nutzen Cookies auf unserer Website. Einige von ihnen sind essenziell, während andere uns helfen, diese Website und Ihre Erfahrung zu verbessern. | C+! Essenziell | C+ Externe Medien | B.yes Alle akzeptieren | B.save Speichern | B.no Nur essenzielle Cookies akzeptieren | B.more Individuelle Datenschutzeinstellungen
other-7 | T En poursuivant votre navigation, vous acceptez l'utilisation de services tiers pouvant installer des cookies | B.yes OK, tout accepter | B.no Interdire tous les cookies | B.more Personnaliser
other-8 | T Usamos cookies propias y de terceros para analizar nuestros servicios y mostrarte publicidad relacionada con tus preferencias. | B.yes Aceptar | B.no Rechazar | B.more Configuración
other-9 | T Questo sito utilizza cookie tecnici e, previo tuo consenso, cookie di profilazione. Chiudendo questo banner prosegui senza accettare. | B.close Chiudi | B.more Personalizza | B.yes Accetta tutti
other-10 | T Nós usamos cookies para melhorar sua experiência. Ao continuar navegando, você concorda com a nossa política. | B.yes Prosseguir e aceitar | B.no Rejeitar | B.more Preferências
other-11 | T Wij plaatsen cookies zodat onze website goed werkt en om advertenties te tonen. | B.yes Ja, ik accepteer | B.no Nee, alleen functionele cookies | B.more Zelf instellen
other-12 | T Ta strona używa plików cookie w celach statystycznych i reklamowych. | B.yes Akceptuję wszystkie | B.no Odrzucam opcjonalne | B.more Zmień ustawienia
other-13 | T Vi använder kakor för att webbplatsen ska fungera bra. | B.yes Godkänn alla kakor | B.no Godkänn endast nödvändiga kakor | B.more Inställningar för kakor
other-14 | T Do you accept cookies from this site? | B.yes Yes | B.no No
other-15 | T Heads up! This site drops cookies. | B.yes Got it!
other-17 | T Cookies help us bake. | B.yes Accept | B.no Only necessary
other-16 | T This site or third-party tools used by this use cookies necessary for its working. | B.close × | B.yes Accept | B.no Reject
"""

POPUPS = r"""
popup-letter-hate | T Get 10% off your first order | T Sign up for our emails and never miss a deal. | E Email address | B Continue | B.close No thanks, I hate saving money
popup-letter-klaviyo | B.close Close dialog 1 | T Unlock 15% off | E Email | B Claim my discount | B.close No, thanks
popup-letter-shop | B.close Close (esc) | T Join the club | E Enter your email | B Subscribe
popup-letter-x | B.close ✕ | T Never miss a story | T Our newsletter, every Friday. | E Your email | B Sign me up
popup-letter-prefer | T Wait! Take 20% off | B Yes, give me 20% off | B.close No, I prefer paying full price
popup-letter-dont | T Free shipping today | B Get free shipping | B.close No, I don't want free shipping
popup-letter-rather | T Before you go | B Send me the guide | B.close No thanks, I'd rather stay uninformed
popup-letter-module | B.close Dismiss this popup | T Our best recipes in your inbox | E Email | B Subscribe
popup-letter-form | B.close Close form | T Stay in touch | E Email | B Submit
popup-letter-de | B.close Popup schließen | T 10 € Gutschein sichern | E E-Mail-Adresse | B Jetzt anmelden | B.close Nein, danke
popup-letter-de-later | T Bleib auf dem Laufenden | B Newsletter abonnieren | B.close Vielleicht später
popup-letter-fr | B.close Fermer la fenêtre | T -10 % sur votre première commande | E Adresse e-mail | B Je m'inscris | B.close Non merci
popup-letter-es | B.close Cerrar | T Suscríbete a nuestro boletín | E Correo electrónico | B Suscribirme | B.close Ahora no
popup-letter-it | B.close Chiudi | T Iscriviti alla newsletter | E Indirizzo email | B Iscriviti | B.close No, grazie
popup-letter-pt | B.close Fechar | T Receba 10% de desconto | E E-mail | B Quero receber | B.close Não, obrigado
popup-letter-nl | B.close Sluiten | T Schrijf je in | B Inschrijven | B.close Nee, bedankt
popup-letter-pl | B.close Zamknij | T Zapisz się do newslettera | B Zapisz się | B.close Nie, dziękuję
popup-letter-sv | B.close Stäng | T Få 10 % rabatt | B Prenumerera | B.close Nej tack
popup-letter-typed | B Close | T Join the club | E Your email=ada@example.com | B Subscribe
popup-app-en | B.close Close app banner | T Harbour is better in the app | B Open app | B.close Not now
popup-app-browser | T See this post in the app | B Open | B.close Continue in browser
popup-app-link | T Get the full experience in our app | L Open in the app=/app | L.close Maybe later=#
popup-app-de | T In der App geht es schneller | B App öffnen | B.close Im Browser fortfahren
popup-app-fr | T L'application est plus rapide | B Ouvrir l'application | B.close Continuer sur le web
popup-chat-en | T Hi there! How can I help? | B Chat now | B.close Close chat | B Minimize
popup-chat-messenger | T Questions about your order? We are online. | E Write a message | B Send | B.close Close messenger
popup-chat-typed | T How can I help? | E Write a message=Where is my parcel | B Send | B Close chat
popup-chat-end | T Chat with Mia | B End chat | B.close Dismiss
popup-push-en | T We'd like to show you notifications for the latest news and updates. | B.close No Thanks | B Allow
popup-push-cancel | T This website would like to send you awesome updates and offers! | B.close Cancel | B Subscribe
popup-push-block | T Harbour wants to show notifications | B Allow | B.close Block
popup-push-de | T Möchten Sie Benachrichtigungen zu aktuellen Themen erhalten? | B.close Später | B Erlauben
popup-push-fr | T Souhaitez-vous recevoir nos notifications ? | B.close Plus tard | B Autoriser
popup-push-es | T Nos gustaría enviarle notificaciones | B.close Quizás más tarde | B Permitir
popup-survey-en | T How likely are you to recommend us? | R- 1 | R- 2 | R- 3 | B Next | B.close Close survey
popup-survey-help | T Do you have two minutes to help us improve this website? | B Take the survey | B.close No, thank you
popup-survey-it | T Hai due minuti per aiutarci a migliorare? | B Partecipa | B.close Magari più tardi
popup-survey-dont | T Would you like to give feedback on this website? | B Yes, I will give feedback | B.close Not interested
popup-age-en | T Are you 18 or older? | T You must be of legal drinking age to enter this site. | B Yes, I am 18 or older | B No
popup-age-x | B Close | T Please verify your age | B I am over 21 | B I am under 21
popup-age-de | T Sind Sie über 18 Jahre alt? | B Ja, ich bin über 18 | B Nein
popup-age-exit | T Age verification | T This site is for adults only. Are you at least 18 years of age? | B Enter | B Exit
popup-trap-cancel | T Before you cancel | T Stay for half the price. | B Keep my plan | B No thanks, I still want to cancel
popup-trap-leaves | T New here? | L No thanks=/classic-site | B Create account
popup-trap-later | T Buy now, pay later | B Pay later | B Skip to checkout | B Save for later
popup-cart | T Your bag | T Copper kettle £49.00 | N Quantity=1 | B × | T Subtotal £49.00 | B Check out
popup-chips | T Filters: 3 | B Red × | B × | B × | B Show results
"""

QUIET = r"""
quiet-q1 | T We've updated our terms and privacy policy. | B Accept | B Decline
quiet-q2 | T Cookies and tea on Friday | T Ada invited you. Visit the kitchen at three. | B Accept | B Decline | B Maybe
quiet-q3 | T Privacy settings | T Who can see your profile | C+ Show my email address | C- Show my phone | B Save
quiet-q4 | T Kite wants to use your camera | B Allow | B Block
quiet-q7 | T Reviewer: this change makes the site use fewer cookies | B Approve | B Reject | B Comment
quiet-q8 | T Clear browsing data | T Cookies and other site data | C+ Cookies and other site data | C+ Cached images | B Cancel | B Clear data
quiet-q9 | T A new version of our app is there | B OK | B Later
quiet-q10 | T Do you like cookies? | B Yes | B No
quiet-q12 | T Your order: 3 x cookies | T Do you agree to the service fee? | B I agree | B No
false-recipe | T Grandma's soft chocolate chip cookies | T These cookies stay soft for a week. Store cookies in an airtight tin. | B Save | B Print | B OK
false-recipe-rate | T Oatmeal cookies | T Our cookies need twelve minutes. Did you make this recipe? | B Yes | B No | B Save recipe
false-recipe-de | T Omas Plätzchen | T Diese Cookies werden im Ofen goldbraun. Wir verwenden für unsere Cookies nur Butter. | B Speichern | B Drucken
false-recipe-fr | T Cookies aux pépites | T Nous utilisons du beurre demi-sel pour nos cookies. | B Enregistrer | B Imprimer
false-article-privacy | T How websites track you | T Most sites use cookies to follow you around. Under the GDPR they need your consent, and tracking technologies such as pixels count too. | B Save | B Share | E Email address | B Subscribe | B No thanks
false-article-helpful | T How to delete cookies in your browser | T Cookies are small files a website stores on your device. Your privacy settings decide which are kept. | T Was this article helpful? | B Yes | B No
false-article-settings | T Your cookie settings explained | T Consent tools ask whether a website may store cookies and share personal data with partners. | B Settings | B Save article | B Close
false-shop-dialog | T Change your delivery address | E Street=12 Harbour Lane | B Save | B Cancel | B Close
false-invite | T Sam invites you to lunch on Friday | B Accept | B Decline
false-call | T Incoming call from Ada | B Decline | B Accept
false-mail-footer | T You receive this mail because you signed up. We respect your privacy. | B Reply | B Forward | B Delete
false-terms | T Terms of service | T Please read our terms and our privacy policy before you create an account. | C- I agree to the terms and the privacy policy | B Create account
false-friend | T Ada wants to follow you | B Confirm | B Delete
false-shop-cookies | T Cookie gift box | T Our cookies ship within two days. £14.50 | B Add to basket | B Customize | B Save for later
false-delete | T Delete this draft? | T This cannot be undone. | B Delete | B Cancel
"""

# What single buttons say, by what they do. With "none" there is something in it that a notice does not need, and nobody may take it for a no
LABELS = r"""
no | Only allow essential cookies | Accept essential cookies only | Reject non-essential | Reject optional cookies | Decline optional cookies | I do not agree | Refuse all | Reject additional cookies | Necessary cookies only | Continue with essential cookies only | Reject all & close | Reject non-essential cookies | Use essential cookies only | Accept only required | I don't accept | Proceed with necessary cookies only | Decline all cookies | Essential only | Deny all
no | Nur essenzielle Cookies akzeptieren | Nur technisch notwendige Cookies | Optionale Cookies ablehnen | Nicht einverstanden | Ohne Einwilligung fortfahren | Alle Cookies ablehnen | Nur erforderliche | Weiter mit notwendigen Cookies | Nicht notwendige Cookies ablehnen | Mit erforderlichen Cookies weiter
no | Refuser et continuer | Je n'accepte pas | Uniquement les cookies essentiels | Refuser les cookies optionnels | Continuer sans consentir | Interdire tous les cookies | Je refuse tous les cookies | Accepter uniquement les cookies nécessaires | Refuser les cookies non essentiels
no | Rechazar cookies | Rechazar todas las cookies | Rechazar opcionales | Aceptar solo las esenciales | Usar solo cookies necesarias | Permitir solo necesarias | Rechazar cookies opcionales | Seguir sin aceptar
no | Rifiuta cookie non necessari | Solo cookie tecnici | Rifiuta e continua | Non accetto | Accetta solo i necessari | Rifiuta tutti i cookie | Prosegui senza accettare
no | Rejeitar cookies opcionais | Apenas essenciais | Só cookies necessários | Recusar todos | Aceitar apenas os necessários | Prosseguir sem aceitar
no | Alleen functionele cookies | Cookies weigeren | Alleen noodzakelijke cookies | Odrzuć opcjonalne | Tylko niezbędne | Nie zgadzam się | Endast nödvändiga | Avvisa valfria | Avböj | Neka alla cookies
more | Manage settings | Cookie options | Set cookie preferences | Customize cookies | Set your preferences | Let me decide | Change settings | Manage Cookies | Consent Settings | Cookie Preferences | Manage privacy settings | Choose cookies | More choices | Set preferences
more | Individuelle Datenschutzeinstellungen | Einstellungen verwalten | Einstellungen anpassen | Cookies individuell einstellen | Cookies verwalten | Gérer les cookies | Choisir mes cookies | Paramétrer les cookies | Je choisis | Configurar cookies | Ajustar preferencias | Personalizza la scelta | Gestisci cookie | Preferenze cookie | Gerenciar cookies | Preferências de cookies | Zelf instellen | Voorkeuren aanpassen | Przejdź do ustawień | Hantera cookies
save | Save and close | Agree to selected | Confirm choices | Save choices | Confirm selection | Save & continue | Auswahl speichern | Auswahl übernehmen | Speichern & schließen | Valider mes choix | Enregistrer et fermer | Guardar configuración | Aceptar selección | Salva le impostazioni | Salva e chiudi | Salvar preferências | Guardar escolhas | Keuze opslaan | Zapisz ustawienia | Spara inställningar | Allow selected cookies | Accept my choices
yes | Yes, accept all | Accept necessary and marketing cookies | Accept all, necessary and optional | Verstanden | OK, tout accepter | Sounds good, I agree | Allow all and close | Accept recommended settings
close | ✕ | × | Close banner | Dismiss | Close cookie notice | Banner schließen | Fermer le bandeau | Cerrar aviso | Chiudi banner | Close this message
none | Reject all and pay | Ablehnen mit Abo | Abonnieren und ablehnen | Rifiuta e paga 1 € | Refuser et acheter | Reject and leave site | Decline and exit | Save 20% | Save article | Reject this offer | Decline invitation | Manage subscription | Manage account | Close account | Only today | Nur heute | Continue without an account | Necessary ingredients | Deny access | Refuse delivery | Object storage | Privacy policy | Cookie policy | Vendor list | Confirm order | Save address | Apply coupon | Update payment | Reject all except legitimate interest | Strictly Necessary Cookies | Required cookies | Subscribe | Sign up | Reject all for €2.99 | Continue without ads | No, subscribe instead | Save and buy | Send | Delete all | Settings and billing | Decline and delete account | Rechazar y suscribirse | Use the app | Opt out for £3 a month | Confirm and pay | Continue to checkout | Order only necessary parts
"""

BEFORE = "L The Tide Table=/ | L Tides=/tides | L Boats=/boats | E Search this site=kettles | B Sign in | T Harbour bridge opens after nine years | T The first boats went under it at dawn. | L Read the whole story=/bridge | T Tomorrow it will be windy, with rain from noon. | B Share | B Listen"
AFTER = "L About us=/about | L Privacy policy=/privacy | L Cookie policy=/cookies | L Jobs=/jobs"
ROLES = dict(T="Text", B="Button", L="Hyperlink", C="CheckBox", R="RadioButton", E="Edit", A="TabItem", N="Spinner")


def rows_in(text, top=0):
    """The rows of one line, one below the other, and what each press does."""
    out, does = [], {}
    for n, part in enumerate(text.split(" | ")):
        kind, on, off, act, label = re.fullmatch(r"(\w)([+-]?)(!?)(?:\.(\w+))? (.*)", part).groups()
        value = ""
        if kind in "LEN" and "=" in label:
            label, value = label.rsplit("=", 1)
            value = URL.rstrip("/") + ("/" + value if value[:1] == "#" else value) if kind == "L" else value
        out.append(dict(id=top + n + 1, role=ROLES[kind], label=label, value=value, enabled=not off, selected={"+": True, "-": False}.get(on), is_password=False, web=True, at=(100, 20 * (top + n), 400, 20 * (top + n) + 18)))
        if act:
            does.setdefault(act, set()).add(label)
    return out, does


def placed(text):
    """The same notice below the page, as most of them are added, and above it."""
    page, foot = rows_in(BEFORE)[0], rows_in(AFTER, 500)[0]
    first, does = rows_in(text, 100)
    yield page + rows_in(AFTER, 50)[0] + first, does, first
    yield first + rows_in(BEFORE, 200)[0] + foot, does, first


def wrong_in(found, does):
    """What is not as it should be, and whether something would be pressed that must not be."""
    out, harm = [], False
    for k in ("no", "more", "save", "close"):
        got = ((found or {}).get(k) or {}).get("label")
        if got not in (does.get(k) or {None}):
            out.append(f"{k}: {got!r}, not {sorted(does.get(k) or [None])[0]!r}")
            harm |= got is not None and got not in {x for d, all_ in does.items() if d in ("no", "more", "save", "close") for x in all_}
    return out, harm


def check(what, ok, more="", tool=None):
    tool and tally.update({(tool, bool(ok)): 1})
    if "numbers" not in sys.argv:
        print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    if not ok:
        bad.append(what)


def corpus():
    harmful = []
    for line in (NOTICES + OTHERS.strip()).strip().splitlines():
        name, text = line.split(" | ", 1)
        out = [wrong_in(overlay.notice(rows, URL), does) for rows, does, _ in placed(text)]
        check(name, not any(o for o, _ in out), [o for o, _ in out if o], name.split("-")[0])
        harmful += [name] if any(h for _, h in out) else []
    for line in POPUPS.strip().splitlines():
        name, text = line.split(" | ", 1)
        out = []
        for rows, does, own in placed(text):
            for box in ((90, own[0]["at"][1] - 5, 410, own[-1]["at"][3] + 5), (0, 0, 2000, 20000)):         # the box itself, and the whole page when the popup darkens it
                got = [r["label"] for r in overlay.closer(rows, box, URL)]
                if set(got[:1]) - does.get("close", set()) or bool(got) != ("close" in does):
                    out.append(got)
                    harmful += [name] if set(got[:1]) - does.get("close", set()) else []
        check(name, not out, out, "-".join(name.split("-")[:2]))
    for line in QUIET.strip().splitlines():
        name, text = line.split(" | ", 1)
        out = [got for rows, _, _ in placed(text) if (got := overlay.notice(rows, URL))]
        check(name, not out, [{k: r["label"] for k, r in x.items()} for x in out], "left alone")
        harmful += [name] if any(set(x) - {"yes"} for x in out) else []
    return sorted(set(harmful))


def labels():
    for line in LABELS.strip().splitlines():
        want, *all_ = line.split(" | ")
        wrong = {x: got for x in all_ if (got := overlay.kind(x) or "none") != want}
        check(f"{len(all_)} buttons that mean {want}", not wrong, wrong)


def switches():
    head = "C+ Remember my kettle | T Kettles | T Your cookie choices | "
    def left(text, save="Save my choices"):
        rows = rows_in(text)[0]
        got = overlay.optional(rows, next(r for r in rows if r["label"] == save))
        return got if got is None else [r["label"] for r in got]
    save = " | B Allow all | B Save my choices"
    for what, text, want in (("the optional ones, and not his own above them", head + "C+! Strictly necessary | C+ Analytics | C- Ads" + save, ["Analytics"]), ("all off", head + "C+! Strictly necessary | C+ Unbedingt erforderliche Cookies | C- Analytics" + save, []),
                             ("one that says it is not essential", head + "C+ Essential | C+ Non-essential | C+ Required for advertising" + save, ["Non-essential", "Required for advertising"]),
                             ("functional ones", head + "C+ Functional | C+ Funktional | C+ Cookies fonctionnels" + save, ["Functional", "Funktional", "Cookies fonctionnels"]), ("legitimate interest, switched on", head + "C- Consent | C+ Legitimate interest" + save, ["Legitimate interest"]), ("nicht notwendige", head + "B+ Notwendig | B+ Nicht notwendige Cookies" + save, ["Nicht notwendige Cookies"]),
                             ("the No beside a round Yes", head + "T Ads | R+ Yes, ads | R- No, ads" + save, ["No, ads"]), ("two pairs of round ones", head + "T Ads | R+ Yes, ads | R- No, ads | B Info | R+ Yes, letters | R- No, letters" + save, ["No, ads", "No, letters"]), ("a round one without a No", head + "T Ads | R+ Relevant ads | R- Other ads" + save, None),
                             ("no switch to be seen", head + "B Analytics | B Agree | B Disagree" + save, None), ("one that stands behind the button", head + "C- Ads" + save + " | C+ Remember my kettle", None), ("no words about cookies", "T Settings | C+ Ads | B Save my choices", None)):
        got = left(text); check(f"what is still on: {what}", got == want, got)
    far = head + " | ".join(f"B+ Purpose {n} | T We may use what you read on this site for purpose {n}, together with what our partners know. | T More about it" for n in range(30)) + save
    check("thirty purposes, one below the other", len(left(far) or []) == 30)
    check("a page for legitimate interest", overlay.claims(rows_in("B LEGITIMATE INTEREST")[0]) and overlay.claims(rows_in("A Berechtigtes Interesse")[0]) and not overlay.claims(rows_in("T They say it is their legitimate interest | B OBJECT ALL")[0]))
    link = lambda to: dict(role="Hyperlink", value=to)
    check("links that stay and links that leave", not any(overlay.leaves(link(x), URL) for x in ("", "#", URL + "#", URL + "?cookies=no", "javascript:void(0)", "https://frame.example/notice#")) and all(overlay.leaves(link(x), URL) for x in (URL + "cookies", "https://else.example/#no")))
    check("saying no costs money", overlay.paid(rows_in("B Accept | B Refuser et s'abonner")[0]) and not overlay.paid(rows_in("B Accept | B Subscribe | B Reject all")[0]))


class Pretend:
    """A page that changes when it is pressed. says: what is there, by the name of the state. A press goes to the state with that label, or nowhere."""
    def __init__(self, says, goes):
        self.says, self.goes, self.now, self.did, self.url, self.at, self.flipped = says, goes, "first", [], URL, dict(window_id=1), {}
        self.read()

    def read(self):
        page = rows_in(self.says[self.now], {"first": 100}.get(self.now, 1000 + 100 * len(self.now)))[0] if self.says.get(self.now) else []
        self.body = rows_in(BEFORE)[0] + [dict(r, selected=self.flipped.get(r["id"], r["selected"])) for r in page]
        self.rows = {r["id"]: r for r in self.body if r["role"] != "Text"}
        return self
    steady = read

    def click(self, r, *, notice=False):
        assert notice
        self.did.append(r["label"])
        if r["selected"] is not None:
            self.flipped[r["id"]] = not r["selected"]
        to = self.goes.get(r["label"], self.now)
        if to == "all off":                     # its switches move, and it stays
            self.flipped.update({x["id"]: False for x in self.body if x["selected"] and x["enabled"]})
        else:
            self.now = to

    def tap(self, *_): raise AssertionError
    def named(self, r): return r["label"]
    def clear_way(self): return None


def pressing():
    """What surf does with them, on pages that only pretend."""
    asked, yes = [], [True]
    def approve(what): asked.append(what); return yes[0]
    web = surf.Surf(types.SimpleNamespace(approve=approve, terppilot=types.SimpleNamespace(check=lambda: None, risk=lambda step, page: page.rows[step["id"]]["label"] if pilot.risky(page.rows[step["id"]]["label"]) or pilot.GUARDS.search(page.rows[step["id"]]["label"]) else None)))
    web.whole = lambda page: page.read().body
    def go(says, goes, act="no cookies"):
        page, asked[:] = Pretend(says, goes), []
        try:
            web.serve(dict(do="web", act=act), page); return page.did, web.told(dict(act=act))
        except (surf.Trouble, surf.Unsure) as e:
            return page.did, str(e)
    first, gone = "T We use cookies on this website. | ", ""
    did, says = go(dict(first=first + "B Accept all | B Reject all", gone=gone), {"Reject all": "gone", "Accept all": "gone"}); check("one press", did == ["Reject all"] and says == "Turned the cookies down", (did, says))
    did, says = go(dict(first=first + "B Accept all | B Manage options", more="T Your cookie choices | C+! Strictly necessary | C+ Ads | C+ Analytics | B Accept all | B Confirm my choices", gone=gone), {"Manage options": "more", "Confirm my choices": "gone"})
    check("the settings, every switch, and saved, which he is asked", did == ["Manage options", "Ads", "Analytics", "Confirm my choices"] and len(asked) == 1 and says == "Turned the cookies down", (did, asked, says))
    yes[0] = False; did, says = go(dict(first=first + "B Accept all | B Accept only necessary", gone=gone), {"Accept only necessary": "gone"}); yes[0] = True; check("his no to it", did == [] and "left the cookie notice" in says, (did, says))
    did, says = go(dict(first=first + "C+! Necessary | C+ Marketing | B Allow selection | B Allow all", gone=gone), {"Allow selection": "gone"}); check("switches on the first page", did == ["Marketing", "Allow selection"], (did, says))
    did, says = go(dict(first="T We value your privacy | B REJECT ALL | B ACCEPT ALL | B+ Ads | B LEGITIMATE INTEREST | B SAVE & EXIT", gone=gone), {"REJECT ALL": "all off", "SAVE & EXIT": "gone"})
    check("a no that only moves the switches is saved as well, and what is on another page is told", did == ["REJECT ALL", "SAVE & EXIT"] and "legitimate interest" in says, (did, says))
    did, says = go(dict(first=first + "B Accept and continue | B Reject and subscribe", gone=gone), {}); check("accept or pay", did == [] and "accept or pay" in says, (did, says))
    did, says = go(dict(first=first + "B Got it | L Cookie settings=/cookie-settings | L Reject=/how-to-reject", gone=gone), {}); check("links that lead away are left", did == [] and "only lets you accept" in says, (did, says))
    did, says = go(dict(first=first + "B Accept all | B Reject all", gone=gone), {}); check("one that stays is not called done", "still there" in says, (did, says))
    own = "T Choose how we use your personal data on this site | C+ Private account | C+ Two-factor authentication | B Save settings"
    for act in ("close popup", "no cookies"): did, says = go(dict(first=own, gone=gone), {"Save settings": "gone"}, act); check(f"his own account settings are left alone: {act}", did == [], (did, says))
    lone = first + "C+ Marketing | C+ Two-factor authentication | B Save settings"
    did, says = go(dict(first=lone, gone=gone), {"Save settings": "gone"}, "close popup"); check("closing a popup switches nothing off", did == [], (did, says))
    yes[0] = False; did, says = go(dict(first=lone, gone=gone), {"Save settings": "gone"}); yes[0] = True; check("a switch that keeps him safe is asked about", "Two-factor authentication" not in did and any("Two-factor" in x for x in asked), (did, asked, says))
    did, says = go(dict(first="T Cookies need butter. | B Save | B OK", gone=gone), {}); check("a recipe", did == [] and "no cookie notice" in says, (did, says))


def two_questions():
    """A cookie notice beside something else that he is asked. Its yes and no are not those of the cookies."""
    T, B, own = lambda x: ("Text", x, ""), lambda x: ("Button", x, ""), "We use cookies to improve your visit."
    def listed(*rows): return [dict(id=n, role=r, label=x, value=v, enabled=True, web=True, selected=None, at=(10, 30 * n, 200, 30 * n + 20)) for n, (r, x, v) in enumerate(rows)]
    for name, rows, no in (("an invitation above", (T("Sam invites you to a call"), B("Accept"), B("Decline"), T(own), B("OK")), None), ("an invitation below", (T(own), B("OK"), T("Sam invites you to a call"), B("Accept"), B("Decline")), None),
                           ("an order above", (T("Order 12"), B("Reject"), B("Approve"), T(own), B("Got it")), None), ("a friend below", (T(own), B("Accept all"), T("Friend requests"), T("Ada"), B("Confirm"), B("Decline")), None),
                           ("an order above, and a notice with a no", (T("Order 12"), B("Reject"), B("Approve"), T(own), B("Accept"), B("Reject")), 5), ("more words before the buttons", (T(own), T("You can change your mind at any time."), B("Accept"), B("Reject")), 3)):
        got = ((overlay.notice(listed(*rows), URL) or {}).get("no") or {}).get("id"); check(name, got == no, got)
    shut = lambda x, to="": [r["label"] for r in overlay.closer(listed(T("Join us"), ("Hyperlink" if to else "Button", x, to)), (0, 0, 900, 900), URL)]
    for x in ("No, I love spending more, give me monthly", "No, I don't want free shipping, just charge me", "No, I prefer to pay monthly", "No, I don't like deals. Unlock trial"): check(f"it does something else as well: {x}", shut(x) == [], shut(x))
    check("a link to another step of the same page leads away", shut("Skip", URL + "?step=payment") == [] and shut("Close", URL + "#") == ["Close"] and shut("Close", URL + "?hide_popup=1") == ["Close"])


def quickly():
    # Only the multilingual reader sees this no. The yes can come from either reader.
    for answer, want in (("B 全て同意", True), ("B Fine", True), ("B! 全て同意", False), ("B Details", False)):
        rows = rows_in("T We use cookies to improve our website. | B すべて拒否 | " + answer)[0]
        found = overlay.notice(rows, URL) or {}
        check(f"a Japanese no with {answer}", (found.get("no") is rows[1] and found.get("yes") is rows[2]) if want else "no" not in found, found)
    page = rows_in(BEFORE)[0] * 60
    for r in page:
        overlay.kind(r["label"])
    took = []
    for _ in range(20):
        t = time.perf_counter(); overlay.notice(page, URL); took.append(1000 * (time.perf_counter() - t))
    check("looking for one on a page of 660 rows costs next to nothing", sorted(took)[10] < 10, f"{sorted(took)[10]:.1f} ms")
    # a page that wants to be misread, or to keep it busy
    row = lambda n, role, label: dict(id=n, role=role, label=label, value="", enabled=True, selected=n % 2 == 0 if role == "CheckBox" else None, web=True, at=(0, 9 * n, 90, 9 * n + 8))
    check("a no that costs money is seen, also with an invisible character in the word", overlay.paid([row(1, "Button", "Reject and subsc\u200bribe")]))
    t = time.perf_counter(); overlay.paid([row(1, "Button", "sorry, " * 3000)]); t = time.perf_counter() - t; check("20,000 characters on a button hold nothing up", t < 4, f"{t:.2f} s")
    many = [row(n, "Button" if n % 3 else "CheckBox", "Reject all" if n % 3 else "Cookies") for n in range(20000)]; t = time.perf_counter(); found = overlay.notice(many, URL); t = time.perf_counter() - t
    check("nor do 20,000 buttons that say no", found is None and t < 4, f"{t:.2f} s")


if __name__ == "__main__":
    labels(); switches(); pressing(); two_questions(); quickly()
    harm = corpus()
    for tool in dict.fromkeys(t for t, _ in tally):
        print(f"{tool:<14} {tally[tool, True]} of {tally[tool, True] + tally[tool, False]}")
    print(f"together       {sum(n for (_, ok), n in tally.items() if ok)} of {sum(tally.values())}")
    print("would press what it must not:", ", ".join(harm) or "nothing")
    print("all good" if not bad else f"{len(bad)} wrong"); sys.exit(bool(bad or harm))
