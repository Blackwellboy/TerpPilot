# A Minecraft teammate

A player of its own that you talk to: "get ten iron", "come here", "how is it going". It walks, digs and crafts by itself, and tells you when it is done or when something goes wrong. An early version, off until you switch the add-on **mate** on in the settings.

It does not touch your own game. No key is pressed in your window and nothing is loaded into it: it is a second player who joins the world you are in.

## Try it without Minecraft

"Start the practice world with my Minecraft teammate and have it get ten iron." That world is made up and small, and it says so. It needs [Node.js](https://nodejs.org/), nothing else.

## In a real world

It joins a **private server on your own PC**, never one on the internet. It has no Minecraft account, so the server has to let players in without one, and therefore must not be reachable from outside.

1. Get the server for Java Edition from [minecraft.net](https://www.minecraft.net/download/server), into a folder of its own. It runs with Java: open a terminal in that folder and start it once with `java -jar server.jar`. It writes `eula.txt` and stops. Read the licence, and if you accept it, write `eula=true` there yourself: neither TerpPilot nor the teammate does that for you.
2. In `server.properties`: `server-ip=127.0.0.1` (only this PC gets in), `online-mode=false` (players without an account), `server-port=25571`. Keep it a world of its own, not a copy you care about.
3. In another folder, with Node.js 22 or newer: `npm install mineflayer@4.39.1 --ignore-scripts`. That is the library it speaks to the game with, about 500 MB with the data of every version.
4. In TerpPilot's folder, write `data/addons-data/mate/world.json`:

```json
{"port": 25571, "version": "26.1.2", "parts": "C:/where/you/put/it/node_modules"}
```

`version` is the version of your server, and your own game has to be the same one. Every test was made with 26.1.2. A newer server may not work with this library.

Start the server, join it yourself with Multiplayer, Direct Connection, `127.0.0.1:25571`, and say "have my teammate get ten iron". If it is still in the practice world, send it away first: "my teammate should leave".

## What it does and does not

- Gets wood, stone, coal and iron, and makes the tools for it. Comes, follows, waits, gives you things, walls itself in, eats.
- Runs from creepers, keeps out of lava and water, and never digs straight down, except out of a treetop through its leaves.
- Builds while you go on playing: "build a wall from here to there, three high", "a bridge over this water", "a house like that one, over there", "make the roof from spruce", "copy this side to the other side", "tear that down". "There" is where you look, "here" is where you stand. It fetches what it does not have, and says how much of what is missing at the end.
- "Higher", "not there", "a bit to the left" and "stop" count while it builds. For more than 100 blocks, before it tears anything down, and before it changes something that it did not build itself, it asks you first. A new house gets its corners before that, so that you see where it will stand. In the dark it walls itself in and goes on in the morning. It has to be near you to see where you look, so say "follow me" before you walk far.
- Digs only what looks like nature, except what you tell it to tear down or to change. It leaves planks, glass, bricks and logs without leaves alone, and it never breaks a chest, a furnace or a bed that it did not set up. It can still take a tree you planted, dig a hole where you do not want one, or dig through a wall of plain stone, sandstone or dirt, which it takes for nature.
- It knows where ore is, also through stone: the game tells every player's program what is in the ground around it.
- **"Get us ready for the night"**: it makes iron tools and food for both, puts up a small house for two with a door, sleeps when you sleep, and tells you what it could not get. A bed needs three wool of one colour. With one bed or none it waits for the morning with you, and the night does not pass faster.
- Smelts iron and cooks meat in a furnace, and takes its own furnace along again.
- "Put 20 cobblestone in my chest", "take two dirt out of my chest": yours only when you say so, and it never takes the last thing out of it. For itself it sets up a chest of its own. After a restart it no longer knows which one that was.
- "Guard me": it stays near you and hits only what attacks one of you, never a player and never an animal. It gets hit too, and it cannot save you when several come at once and you stand still.
- Hunts for food, but no animal inside a fence and none with a name. It looks for the fence about fifteen blocks around the animal: in a bigger pasture it can take one of yours.
- Does not attack on your word. In the practice world it cannot smelt, use chests, guard you, put up the house for two or sleep.
- "Stop" ends what it does. When TerpPilot closes, it leaves.

## How it did

The scores of getting iron, coming and following are [on the front page](../README.md#how-well-it-works), counted by the server and not by the teammate. It got its ten iron in a few minutes, and never died on the way. The one time it did not, it got stuck at eight and said so. Before those runs came eight first tries that all failed.

**The first evening does not work every time yet.** It was tried on December 23, 2026, in six new worlds, with a program as the second player. Of thirteen evenings three broke off early. In the other ten the house stood before dark eight times, the second player could get in and nothing else could five times, and had iron tools and food four times. Seven of them went on until it was dark: five reached the morning, in the other two the check ended at night with both alive. Everything went right in three. The teammate never died. The second player died three times, all in one evening, outside the house.

Of the single abilities, smelting, cooking and hunting went wrong once in nine runs at most. Its own chest worked in less than half of them; in two of the misses it was the check that looked for it too near. On guard for four minutes in the dark, it kept the second player alive in five runs, and in two that player died.

[Every run](../results/2026-12-23-minecraft-evening.json) is in the list, also those that failed. The program was improved in between, and not all of the last repairs were tried in the game again. When you run, it can still fall behind, and then it catches up. It hands nothing over while you are in deep water, because it would sink. No person has played a whole evening with it yet.
