# TerpPilot and your phone

Two things that do not need each other: **use TerpPilot from your phone**, over your own network, and [**get a note on your phone**](#a-note-to-your-phone), through a push service.

Your phone can ask TerpPilot for things from the sofa: talk or type there, see each step, and read what came of it. The PC does the work, and the PC alone takes your yes.

There is no app to install and no server in between. The phone opens a page that comes from your own PC, over your own network. It is off until you switch it on.

This is new, and nobody has tried it with a real iPhone or Android phone yet, nor with the question of Windows' firewall. What your phone or Windows shows may differ from what stands here.

## Switch it on and pair a phone

1. In TerpPilot, open **Settings** and switch on **Use it from your phone**.
2. If Windows asks whether Python may use the network, read [the next part](#what-windows-firewall-asks) first.
3. Press **Pair a phone**. You see a QR code, an address and a code of ten characters. They are good for five minutes and for one phone.
4. Point the phone's camera at the QR code. On an iPhone use the Camera app, not the code scanner in the Control Center: that one opens a browser of its own. Or type the address into the phone's browser, with `https://` in front, and then the code.
5. The phone warns you that it cannot check this PC. That is expected, because your PC made its certificate itself. Go on: **Advanced** and then **Proceed** in Chrome, **Show Details** and then **visit this website** in Safari. Your browser's words may differ a little.
6. To be sure that the page is really your PC's, press **More** below the switch in the settings. It shows the SHA-256 fingerprint of the certificate. The phone's browser shows one in its certificate details, and the two have to be the same.
7. Give the phone a name and press **Pair**. It then shows three digits, and the bar on the PC asks you with a number too. Press **Allow** only if both numbers are the same, otherwise **Don't allow**. A spoken yes does not count here. Without an answer it is a no, after five minutes, or after about one during a call.

You can pair up to five phones. To take one out, press **Remove** beside it in the settings. It is out at that moment, and a request of it that still runs ends. Timers, schedules, routines and background agents that it started go on: end those on the PC. A phone that has not been used for 30 days has to be paired again.

## What Windows' firewall asks

The first time, Windows may ask whether **Python** may communicate on your networks. TerpPilot runs in Python, so that is the name it shows. Tick **private networks** only, leave public networks alone, and allow it. If you say no or close the question, everything else goes on working, but no phone can reach the PC, and Windows may not ask again. If your Windows account is not an administrator, it stays blocked whatever you press: then an administrator has to do what stands below.

If you said no by accident: open **Windows Security**, **Firewall & network protection**, **Allow an app through firewall**, **Change settings**, and tick **Private** beside Python. Your home network has to be a private one for Windows as well: **Settings**, **Network & internet**, your network, **Network profile type**, **Private network**. Never do that in a café or a hotel.

TerpPilot changes nothing about the firewall itself, and you never have to switch it off.

What you allow there is Python, not TerpPilot alone. Another program that runs in the same Python can then be reached from your network too, if it opens a port. Windows also keeps the permission after you switch the phone off here. To take it back, remove the tick in the same list.

## What a phone can do

- **Ask for something**, as if you had typed it on the PC. It gets in line behind what you are doing there, and waits while you dictate. One request from a phone runs at a time.
- **Talk**, up to 30 seconds at a time, when this PC has a speech model of its own. Hold the button while you talk, or tap it to begin and again to send. The sound goes to the PC and is written down there. It never goes to a speech service or to a speech server that you chose for yourself. Without such a model, use the microphone on the phone's keyboard. That one belongs to the phone, and its maker decides where the sound goes.
- **See its own steps, questions and results.** Of a question it gets the main lines. All of it is on the PC, together with the name of the phone that asked. Passwords, keys and card numbers that are recognized as such are left out. In the menu of the page you can have results read aloud, with the voice of the phone's browser.
- **Stop what it asked for.** What you started on the PC goes on.
- **Say no** to a question that its own request brought up, with **No, leave it**.
- **Get a picture of the window in front**, once, each time somebody presses **Show the window**. It is not stored on the PC, but whoever holds the phone can take a screenshot of it. Password managers, everything on your [private list](PRIVACY.md#apps-and-sites-it-leaves-alone) and TerpPilot's own windows are not shown.

## What it cannot do

- **It can never say yes.** Whatever [needs your yes](SAFETY.md#what-needs-your-yes) is asked on the PC, and has to be answered there. No words from a phone answer a question.
- While the PC is locked, it takes no request and no sound from a phone, and gives it no picture. A request that already runs goes on, and the phone still shows its steps and can stop it.
- Its page does not show your settings, your history, the steps of what you ask for on the PC, or questions of other programs. It can still **ask** about much of that: see below.
- It cannot end a call, change how TerpPilot listens, or tell it that you have done your part. Those words belong to the PC.
- What it wants done **later**, on a schedule, when something happens or as a routine, needs your yes on the PC. Reminders and timers do not. So does changing a routine, and going on with one that stopped. It cannot show TerpPilot something by hand either.
- It sends nothing to your other AI apps by itself: you see the message on the PC first and say yes there.
- It cannot change the limits for calls and agents, whether every step is said, or which notifications are never read.
- It cannot give TerpPilot the private address of a calendar.

## What it does not protect from

- **Whoever has the phone can give orders.** The page asks for no password. Lock your phone, and [remove one](#switch-it-on-and-pair-a-phone) that you lost or gave away. Your yes is still needed for everything [on the list](SAFETY.md#what-needs-your-yes), but opening, clicking, typing, reading, timers and reminders are not on it.
- **It can ask for what you could ask for.** What you copied last, what TerpPilot remembers about you, what stands in an open mail: the answer goes to the phone. Your private list holds here too. So pair only phones of people who may know all that.
- **A picture shows what is there.** What is private and stands in an ordinary window is in the picture, so put the apps and sites that nobody should see on the private list first.
- **Other networks.** TerpPilot goes by what Windows calls the network. In a public one it does not open, and it closes within about ten seconds when the network becomes one. Windows calls a new network public unless you chose otherwise, so a café or a hotel is one as long as nobody changed that. If you made it private, or Windows does not say what it is, the page is open there as well while the switch is on. Nobody gets in without being paired, but keep public networks unticked in the firewall. To be surest, switch it off before you travel. You then pair your phones again at home.
- **The first visit.** The phone cannot know by itself that it reached your PC and not another one that pretends to be. A device in your network that pretends to be your PC could pass the code and the number on. Then both numbers are the same, and that device is let in. Only the fingerprint shows it, so compare it before you press **Pair** if you do not trust everybody in your network. If the certificate warning comes back when you do not expect it, remove the phone and pair it again.
- **Somebody in your network can get in the way of pairing** by using up the tries of a code. That lets nobody in.
- **What it asks for goes where your own words go:** to the brain that you chose, and in the log on this PC, with the name of the phone. During a call the voice says what came of it, so a ChatGPT voice gets that too. [PRIVACY.md](PRIVACY.md) has the table.

## When it does not work

- **The page does not open.** Is TerpPilot running, and the switch on? Are both on the same network? Phones like to go back to mobile data, so look for the Wi-Fi sign.
- **Same Wi-Fi, still nothing.** Guest networks, and some routers, keep devices apart from each other. Use the normal network. Then look at [the firewall](#what-windows-firewall-asks).
- **Android 17 or newer** may ask whether the browser can find devices nearby. Allow it: **Settings**, **Apps**, your browser, **Permissions**, **Nearby devices**.
- **It worked last week, and now the PC does not answer.** Load the page again. Chrome forgets after about a week that you accepted the certificate, and asks once more. Before you go on, compare the fingerprint with the one in TerpPilot's settings, under **More**. If it differs, stop, and remove the phone.
- **A VPN** on the phone or on the PC may lead past your home network. Switch it off for a moment, or let it allow the local network. With a VPN on the PC, look at the address in the settings: if it is not one of your home network, switch the phone off here while the VPN is on, because others in that VPN could open the page.
- **This PC is not in a home network right now** in the settings: it only listens at an address of a private network, such as 192.168.x.x. It looks again every ten seconds.
- **Windows treats this network as public** in the settings: there it stays closed. If it is your home network, change that in Windows: **Settings**, **Network & internet**, your network, **Private network**. It then opens by itself within about ten seconds. Never do that in a café or a hotel.
- **Another program has port 47625:** close that program. TerpPilot tries again by itself.
- **It worked yesterday.** Your router may have given the PC another address. The settings show the new one. Pair the phone again there, accept the new certificate, and remove the old entry, because it still counts as one of the five. If your router can keep one address for the PC, that does not happen again.
- **cryptography is missing:** close TerpPilot and run `.\install.cmd -Keep`.
- **It heard nothing, or there is no button to talk:** this PC has no speech model of its own right now. Type, or use the microphone on the phone's keyboard.

## Switch it off

The same switch closes the door, ends what a phone asked for, and forgets every phone and the certificate. "Delete everything" forgets the phones as well, but leaves the switch on.

The phone itself keeps its key as a cookie, the name you gave it and whether it reads aloud. **Unpair this phone** in the menu of the page takes out the key and ends the pairing on both sides. A key that the PC has forgotten opens nothing.

## A note to your phone

"Send this to my phone: buy milk." "Tell my phone when the render is done." You see the text, say yes, and it goes to your phone as a push message. Off until you set it up and switch the add-on **phonenote** on in the settings. This goes one way, from the PC to the phone.

It goes through [ntfy](https://ntfy.sh/), a free and open push service: an app on your phone listens to a **topic**, and TerpPilot sends to that topic.

### Who can read it

- **Anyone who knows the topic's name.** On ntfy.sh a topic has no other lock, so its name is a password. Use a long random one and show it to nobody.
- **Whoever runs the server.** The text is not encrypted from end to end. ntfy.sh keeps messages for 12 hours by default, and passes them on through Google's push service. Its log has topic names and internet addresses. [What its maker says](https://docs.ntfy.sh/faq/). If that is too many people, run a server of your own.
- **Whoever sees your phone's lock screen**, if it shows notifications.

So no passwords, no codes, nothing about others that they would mind.

### Set it up

1. Install the ntfy app on your phone and subscribe to a topic you make up: at least 16 random letters and digits.
2. On the PC, press the Windows key, type *environment variables*, open **Edit environment variables for your account** and add `NTFY_TOPIC` with your topic as its value. TerpPilot never writes the topic down.
3. In TerpPilot's folder, write `data/addons-data/phonenote/phonenote.json`. It holds the **name** of the variable, not the topic:

```json
{"server": "https://ntfy.sh", "topic": "NTFY_TOPIC"}
```

4. Switch **phonenote** on in the settings, start TerpPilot again and say "send this to my phone: hello".

A server of your own needs an address with https, unless it runs on this PC. If it wants an access token, put that in a variable too and add `"token": "NTFY_TOKEN"`.

### What it does and does not

- Every text is shown first and waits for your yes.
- **"Tell my phone when the render is done"** asks for that yes right away, because you may be gone later. It counts for that one text, once, for 24 hours. After that, or after TerpPilot was closed, it asks again when it happens, and without an answer nothing is sent. What it can watch for is in [Tell me when](ROUTINES.md#tell-me-when). TerpPilot has to stay open.
- **One way only.** This add-on reads nothing from your phone, and nobody can say yes or give an order through it.
- "Sent" would be too much to say: it tells you that the server has it. Whether your phone rang it cannot see. If the server gives no clear answer it says so, and does not send again by itself.
- Text only, 1000 letters at most.
- The text is not in TerpPilot's logs from this add-on. The words you said are, as with any request.

It was tried with a stand-in for ntfy on the same PC, not yet with ntfy.sh and a real phone.
