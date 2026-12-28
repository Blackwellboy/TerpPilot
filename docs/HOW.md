# How it works

<p align="center"><img src="media/how-it-works.png" alt="Ears and voice hear you, a brain plans, code acts and then reads the window again, and risky steps wait for your yes" width="860"></p>

You say: *"Add an order for Ada, two brass gears."*

1. **Hear.** Whisper on your PC writes down your words each time you pause. With the live voice, OpenAI hears you too.
2. **Is it a short command?** "Next tab" or "go to home" is matched against the names on your screen. One clear match is pressed at once, without a model.
3. **Read.** The window tells its buttons, fields and values by name, through the interface Windows has for screen readers. This begins when you start talking, not when you stop. If a window tells nothing, its picture is read on your PC: the words, buttons and icons in it. A brain that can look at pictures gets that picture too.
4. **Think.** The brain gets your words and that list, and writes short steps: this field, that value, this button. It never touches anything itself.
5. **Do.** Code runs each step while the next one is still being written. It works through the window, so your mouse and keyboard stay yours. A few programs hear a key or a click only when they are in front: they come up for a moment, a click there borrows your mouse, and then you are back where you were.
6. **Ask.** Before a step that sends, buys or deletes, code stops and waits for your yes. The model has no say in that.
7. **Check.** Code reads the window again. "Done" means that it saw the result, not that the model believes in it.

**Why not look at the screen, as others do?** A list of names is small. It is quick to send, quick to understand, exact about what a button is called, and small enough for a model on your own card. The price: apps that paint themselves have to be read from their picture, which is slower and less sure, and an icon without a name has to be guessed.

## Every part swaps

| Part | Its job | Choices |
|---|---|---|
| Brain | Plans every step | Claude, ChatGPT, an API key, a local model |
| Thinker | Hard questions, diagrams, lessons | The same |
| Voice | Talks with you | ChatGPT's live voice, Windows' own voice, Kokoro or Piper on your PC, a voice on your own speech server, none |
| Ears | Hear short commands, or everything with the local voice | Whisper, large to tiny, on the card or the processor, a model on your own speech server, or ElevenLabs with your own key |
| Hands | Press and type in the background | [Cua Driver](https://cua.ai/docs/cua-driver), and TerpPilot's own code for web pages. This part has no other choice |
| Add-ons | Drawing, agents, routines, files, clips and more | Leave out what you do not want, or [build your own](../kit/GUIDE.md) |

You choose on the settings page, or in the file it writes, `data/setup.toml`: [setup.example.toml](../setup.example.toml) shows what can stand there. How good each brain is: [MODELS.md](MODELS.md). Where the code for each part is: [AGENTS.md](../AGENTS.md#where-things-are).
