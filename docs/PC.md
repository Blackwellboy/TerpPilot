# Windows, files and clips

## Windows and sound

- "Put Chrome left and Discord right." "Move this to my other monitor." "Hide everything."
- "Keep this window on top."
- "Set the brightness to 40." It is made for the built-in screen of a laptop too, but nobody has tried that yet. A screen on a cable may need DDC/CI switched on in its own menu.
- "Pause." If a video plays in front of you, it stops just that one. Otherwise it stops every player that Windows knows of, and for the next hour, telling it to play goes on with those, unless you started one again yourself.
- "Save this layout as my streaming setup." Later: "Put up my streaming setup."
- "Switch the sound to my headphones." "Turn Discord down to 30." "Mute my mic."
- "Dark mode." "Open the Bluetooth settings." "Why is my PC so slow?"
- "What did I copy?" "Paste the one before that." It keeps the last 20 texts you copied in memory, until you close TerpPilot.
- "Start recording." "Stop recording." That is OBS, which has to be open.
- "Turn Bluetooth off." Off always asks, because your headphones or your mouse may be on it.
- "Lock the PC." Restarting and shutting down ask first.

## Files

- "Find the PDF I downloaded yesterday." Then "open it", "show me where it is", "rename it to invoice March" or "move it to Documents".
- "Find the document about the lease I opened yesterday." It looks inside documents as well.
- "Clean up my downloads." It sorts them into folders by kind, or by month if you say so. Second copies, ZIPs that are unpacked already and installers older than a month go into the Recycle Bin. You see the plan first, and nothing is deleted for good. "Put my downloads back" undoes it.
- "Sort my photos by month." The loose photos in your Pictures folder go into a folder for each month, by the day they were taken where the photo says so. "Sort the photos in downloads by month" works too. You see the plan first.
- Rename many files: mark them in their folder and say the new name, with a number behind it. Up to eight are renamed at once; with more, you see each old and new name first and say yes. "Undo that" brings the old names back.
- Make the pictures you marked smaller, turn them into JPG, or "Make a PDF out of these pictures." That goes for the HEIC files of a phone too. Smaller means 1 MB at most, unless you say how much. The originals stay as they are, so it only asks when there are more than eight and you did not mark them.
- "Take a screenshot of this window." "Zip this folder." "Unzip it."

Deleting always asks, and goes to the Recycle Bin. Emptying the bin asks too, and that is for good. If a file would replace another one, it asks too.

## Look after the PC

- "My printer is offline." "My Wi-Fi keeps dropping." "No sound." It looks for the cause first. Each repair waits for your yes, and Windows may ask for its permission too. It never deletes or installs anything for this.
- "What's eating my space?" only looks. "Free up space" shows you second copies, old installers and unpacked ZIPs, and puts them in the Recycle Bin after one yes. The space is free once you empty the bin.
- "Back up my documents to the external drive every Sunday at 8 pm." Without a time it does it once, now. It asks before it sets anything up. Nothing is deleted there, and of a file that changed, the version before is kept too. It runs while TerpPilot is closed, as long as you are signed in to Windows and the drive is plugged in. Files that are only in the cloud are left out, and it tells you how many. "Did my backup work?" "Run my backup now." "Stop my backup."
- "Check my documents backup." It reads the originals and their copies in that scheduled backup and counts which match, differ or could not be checked. Say Stop at any time. It changes nothing and leaves earlier versions out of the check.
- "What starts with Windows?" Then "stop Discord from starting with Windows". The program stays installed.
- "Install VLC." "What needs updating?" "Update everything." "Uninstall VLC." This goes through winget, Windows' own package manager. You see the exact program and version first, and your yes also accepts its licence. "Undo that" does not bring back a program you removed.
- "Turn off the ads in Windows." "Show file endings." "Bring back the old right-click menu." You see each setting as it is and as it will be before you say yes. "Put my Windows settings back" works weeks later too.

## Clips

- "Cut the first ten seconds off my last recording and add subtitles."
- "Make it vertical and small enough for Discord, 10 MB."
- "Take the silent parts out." "Turn the last five seconds into a GIF."
- "Get me a good picture for the thumbnail."
- "Make three short vertical clips of the best parts with small white subtitles." It shows you which parts, and asks first.

Ask for everything in one sentence and it is done in one go, in the background. **The original is never changed**: the result is a new file next to it. This needs [ffmpeg](https://ffmpeg.org).

## Reading and listening

- "Read this page to me." "Skip this part." "Go on where you stopped."
- "Give me the short version of this video." "Jump to where he talks about the price." On YouTube, from the video's own transcript.
- "What did he just say?" about whatever is playing. This is **off** until you turn on "Hear what the PC plays" in Settings, because it hears the other people in a call as well. It keeps the last three minutes in memory during a call, while captions are on, or while you have it listen for a name, and never on disk.
