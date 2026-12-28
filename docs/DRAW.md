# Drawing and teaching

<p align="center"><img src="media/diagram.png" alt="A diagram drawn by TerpPilot: orbit is about sideways, not up" width="860"></p>
<p align="center"><sub>One sentence, about 15 seconds, no touch-up: "Draw me a diagram of how a rocket gets to orbit."</sub></p>

## Draw on what you are looking at

- "Circle the subscribe button." "Underline the second paragraph." "Cross that out."
- "Draw an arrow to the export button and write: start here."
- "Draw a cat."

A mark sticks to its thing: scroll, and it goes along. "Undo that", "make it red" and "clear the drawings" work as you would think.

## Whole diagrams

- "Draw me a flowchart of how a refund works."
- "Make a timeline of the space race." "Make a pie chart of these numbers."
- "Make it simpler." "Take the last one away." "Add a cache in front of the database."

The model decides what the picture says. Code does the layout, so boxes do not overlap and arrows go around things. If [Excalidraw](https://excalidraw.com) is in front, it draws there, with real shapes that you can move afterwards. Otherwise you get a board over the screen.

In Paint it draws things and plain shapes, not whole diagrams: say "Open Paint and draw a cat", or have Paint in front. The drawing is pasted onto the page step by step, clear wherever nothing is drawn, in a place where the page is white.

## Explain it to me

"Explain how a candlestick chart works, draw it." It talks and draws at the same time, step by step. Cut in with a question whenever you like.

## Show me how

"Show me how to turn on dark mode here." This time you do the clicking. It points at the next button, says one line, notices that you pressed it and goes on.

| Say | |
|---|---|
| "Where is the export button?" | Only points at it |
| "Again." "Why?" "Back." "Skip this." | As with a patient friend |
| "Do this one for me." "Do the rest." | It takes over |

### With the keyboard alone

"Show me how to change the theme with the keyboard." You get one key or shortcut at a time, all in words: which control has the focus, what to press, and where you landed. It goes on only when the window says that the focus moved or the step is done, and it presses nothing itself. While a guide is open, ask for the same with the keyboard and it starts over that way.

A shortcut comes from the window if the window names one for that control. One that only the AI model knows is called a guess. Otherwise it is Tab and the arrows, and always so for a control that deletes, sends or buys. If the step itself is a shortcut that can do that, it warns you first. A window that does not name its controls cannot be done this way, and it says so.

Tried with a stand-in for the window and the model, not yet in real programs, and with no screen reader. A screen reader has keys of its own, which may change what a key does.

## Follow a video

"Follow this video with me." It stops a YouTube video after each step. If you do it in a program, it points at the place there and goes on when you did it. With cooking or a guitar, say "next". "Again", "go back a step", "skip this one" and "which step is this?" work too, and "let it play" ends the stops. It needs a video with captions.

## Test me

"Cover the important words and test me." On a web page it covers up to 12 words, reads you each sentence with a gap, and takes the cover off when you say the word. "Give me a hint" and "skip it" help, "stop the quiz" ends it. In a PDF it cannot cover anything, so it only asks. The text goes to your brain.

What you missed is kept on your PC. Another day, say "test me on what I missed". It does not remind you by itself.

## Good to know

- Diagrams are the hardest thing it does. With a small local model they can come out odd or empty: give hard questions a bigger one, see [LOCAL.md](LOCAL.md#fine-tuning-the-settings).
- Drawing over the screen needs TerpPilot's own window (Electron). If setup could not get it and TerpPilot opened in Edge, that part is missing.
- Streaming? Switch off "Show in recordings and streams" in Settings. That hides the bar and all drawings from OBS and screen shares. You still see them.
