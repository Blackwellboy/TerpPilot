# Other languages

TerpPilot is made for English. **Settings**, **Language** has 31 more, and **Detect**. The words were tested by a program only. **No native speaker has checked any of them**, and nobody has tried them with real speakers. Is a word wrong or missing? [Say so](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).

## What works in them

- **Short commands, without a model:** opening, clicking, scrolling, sound, tabs, searching, timers, alarms, lists and the rest of [the commands](COMMANDS.md), each in a few usual ways to say it. Another way of saying it goes to your brain.
- **Everything else you ask** goes to your brain, which has to know the language.
- **What it asks before a risky step** is in your language. Names, and what stands on a page, stay as they are.
- **Your yes, no and stop** are the words of your language, and the English ones.

The settings page and most words on the bar stay English. Dictation writes in the language you chose, but corrections such as saying another day instead work only in English.

## What counts as a yes

Only the words on the list of your language, so that nothing goes out by mistake. Many everyday words for yes also mean that you are listening, and those do nothing: it goes on waiting. **In Korean and Chinese that includes the usual short answers.** The English yes counts in every language, and so does the button on the bar. Each of these was put through the program, without a microphone:

| Language | A yes | Not a yes | Stop |
|---|---|---|---|
| Spanish | sí, hazlo, adelante | vale, claro, ok | para |
| German | ja, mach das, schick es ab | klar, gut, okay | stopp |
| French | oui, vas-y, je confirme | d'accord, ok, bien sûr | arrête |
| Portuguese | sim, pode fazer, confirmo | claro, tá, ok | para |
| Italian | sì, fallo, confermo | va bene, certo, ok | fermati |
| Arabic | نعم, نفذ, أوافق على ذلك | أيوه, تمام, طيب | توقف |
| Bulgarian | да, направи го, потвърждавам | добре, окей | спри |
| Catalan | sí, fes-ho, endavant | d'acord, val | para |
| Chinese | 是的, 确认, 执行 | 是, 好, 好的, 对, 可以 | 停 |
| Croatian | da, učini to, potvrđujem | može, svakako, u redu | stani |
| Czech | ano, udělej to, potvrzuji | jo, dobře, jasně | zastav |
| Danish | ja, gør det, jeg bekræfter | jo, okay, jep | stop |
| Dutch | ja, doe maar, ga je gang | oké, prima, goed | stop |
| Finnish | kyllä, tee se, vahvistan | joo, juu, okei | seis |
| Greek | ναι, κάν' το, προχώρα | εντάξει, οκ | σταμάτα |
| Hebrew | כן, תעשה את זה, מאשר | בסדר, אוקיי | עצור |
| Hindi | हाँ, कर दो, भेज दो | जी, ठीक है, ओके | रुको |
| Hungarian | igen, csináld, mehet | jó, oké, rendben | állj |
| Indonesian | ya, iya, lakukan | oke, boleh | berhenti |
| Japanese | はい, 実行して, 承認します | うん, ええ, いいよ, お願いします | やめて |
| Korean | 해 줘, 진행해, 승인할게요 | 네, 예, 응, 그래, 좋아 | 멈춰 |
| Norwegian | ja, gjør det, jeg bekrefter | jo, ok | stopp |
| Polish | tak, zrób to, potwierdzam | dobrze, okej, jasne | stój |
| Romanian | da, fă asta, confirm | bine, ok | oprește |
| Russian | да, сделай это, подтверждаю | ага, хорошо, ладно | стоп |
| Slovak | áno, urob to, potvrdzujem | hej, dobre, ok | stoj |
| Swedish | ja, gör det, jag bekräftar | jo, okej, visst | stopp |
| Thai | ใช่, ทำเลย, ยืนยัน | ครับ, ค่ะ, ได้, ตกลง | หยุด |
| Turkish | evet, yap, onaylıyorum | tamam, olur | dur |
| Ukrainian | так, зроби це, підтверджую | добре, ага, гаразд | стоп |
| Vietnamese | có, đồng ý, làm đi | vâng, ừ, ok, được | dừng |

These are examples; the whole lists are in [languages.toml](../src/languages.toml) and [languages](../src/languages/README.md). A stop works in all of them at once, whatever you chose.

## Risky buttons

The words for sending, posting, buying, deleting, installing, signing out and the like are known in all of them, whichever language you chose, because a program can be in another one than you. Rare words for them can be missing.

**A button that only says OK, Yes or Continue** goes by the question above it. For that it uses the same words, so a question that asks for something in other words than those on the usual buttons can be missed. Stay at the screen when something could be lost.

## Hearing you

- **ChatGPT's live voice** hears you without another model. **Detect** goes by the ears of this PC, so with this voice too it needs the model below.
- **This PC's own ears** know only English at first. The other languages all share one more model: about 1.6 GB for an NVIDIA card, or 480 MB for the processor. Settings says when it is missing. In TerpPilot's folder:

  ```powershell
  .venv\Scripts\python src\configure.py --ears gpu --languages
  ```

  Write `cpu` instead of `gpu` without an NVIDIA card.
- **A speech server** needs a model that knows your language. TerpPilot cannot check that.
- **ElevenLabs** is told which language you chose.

**Detect** starts in English and changes when it is sure, after a sentence of more than about a second, or two and a half with a speech server. A single word changes nothing, and neither does anything you say while a question waits. If you speak only one language, choose it.

## Speaking to you

- **ChatGPT's live voice** is told to speak your language, and to ask before a risky step in the exact words it is given.
- **Windows' own voice** needs a voice for your language, from Windows Settings, Time and language, Speech. Without one nothing is said, and you read the answers on the bar. Settings tells you.
- **Kokoro and Piper** have one language for each voice, the one you put there. For all others Windows' voice takes over.
- **A voice on a speech server** is used for whatever you chose. Whether it can speak that is up to its model.
