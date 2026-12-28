# A language of its own

One file here is one language: `nl.toml` is Dutch, called by the letters Whisper uses for it. The five in `../languages.toml` are the pattern to follow. No code has to change.

1. Copy the German or the Spanish blocks of `../languages.toml` (`[de]`, `[de.wants]`, `[de.numbers]`, `[de.do]`, `[de.says]`, `[de.when]`, `[de.cards]`, `[de.about]`, `[de.gaps]`) into `xx.toml` and write what a native speaker really says to a PC, not a word for word translation. The comment at the top of `../languages.toml` explains every list. What is missing is said in English, and the test names it.
2. Add `[xx.presses]`, see below.
3. Write `../../lab/languages/xx.toml` with whole sentences, before you look at the patterns again.
4. `python lab/tongue_test.py xx` and `python lab/ends_test.py xx` say what is missing or cannot work. Then run both without a language: all of them have to live together.

## What matters most

- **yes** has only words that can mean nothing else. No "ok", "good", "right", "sure" and nothing said while listening. A wrong yes sends or deletes something.
- **no** has every short word that turns an answer around, "wait", "but" and "not yet" too. It counts anywhere in a short answer.
- **opens** has how somebody begins to ask for something: "could you", "I want you to". A "yes" that ends with one of them was cut off by a pause and is no yes yet.
- **stop** works in every language at once, but only as all that was said. So no word that is an everyday answer in another language, and never one of this language's own commands.
- **before** (optional) holds "first", "before that": "close Word, but save first" is not carried out from the front. **ordinary** (optional) holds everyday words that are a stop in another language, such as "alt" (everything) in Danish: here they stop nothing. The numbers never do.
- In **yes** and **no** the plainest word stands first.
- **brings** (optional) says which words fetch the full instructions of an ability for a small local model. With it goes a sentence marked `[xx]` in `lab/sentences.py`.
- **risky**, **first** and **link** hold buttons in every language at once. Forms as they stand on real buttons: infinitive, imperative, and nouns where programs use them. What must not be held (menus, "payment methods", "my orders") goes into `ordinary` of the test.
- **says**: short, friendly, informal where that is usual towards a program, and without saying whether TerpPilot is a he or a she. Each `{}` stays, in the same order. Every question ends with the words of `go`, and those stand at the end as a sentence of their own.

## What only some languages need

| | |
|---|---|
| `the = ["il ", "l'", "ال-"]` | with `'` or `-` at its end an article is joined to the word behind it |
| `"{x}'i aç"`, `"{x}를 열어"` | an ending right behind a hole belongs to the pattern. Write each form it can have |
| `"{x}を開いて"` | Japanese, Chinese and Thai are compared letter by letter, so spaces do not matter there. A single letter in `and`, `more` or `no` counts wherever it stands: take longer ones |
| `[xx.names]` | `"Ютуб" = "YouTube"`: how sites and programs are written in this script |
| `that`, `beside` in `[xx.wants]` | "that" in "remember that ...", and small words after the verb: "remember *for me please*". Plain words |
| `never` in `[xx.wants]` | "don't forget": what looks like `drop` and is the opposite |

## `[xx.presses]`

Words as they stand on buttons. Plain words, with `[...]` and `(a|b)` as above. In languages that effects.py knows already (nl pl tr ru sv ja zh ko ar) its own lists go first, and only the `say_` lists, `writes` and `never` are needed, and `nouns`.

    unsubscribe block leave unfriend        one press asks. leave: groups, channels, servers, not pages or full screen
    unfollow report decline cancel ask archive        only a long list of them asks. ask: invite, follow, subscribe, connect
    nouns       group, server, channel, chat, account, contact, person, everybody ...
    on          what a button says that only goes on: OK, continue, next, done, apply, start, save, I understand. The question above it is read then
    backs       the button that only leads back: cancel, back, keep. The first is the usual one
    pushes      how a question says "press": a yes to "press Cancel?" is none to the button that waits
    spares      harmless labels that have a held word in them: unblock, sent items, order history. "=find and replace" only as the whole label
    lets        allow, accept, agree, always, yes, confirm, trust, turn on, sign in ...
    mild        like, save, mark, read, done, show, more, open, copy ...
    say_unsubscribe say_block say_leave say_unfriend        how somebody asks for it himself: "block", "leave the", every form
    writes      write, say, search, read ...: what comes behind is not an order to press
    never       not, never, without, how, why, if: then it is no order either
