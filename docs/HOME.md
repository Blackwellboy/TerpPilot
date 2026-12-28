# Lights, heating and doors, through Home Assistant

If [Home Assistant](https://www.home-assistant.io/) runs your home, TerpPilot can work it by its documented [REST API](https://developers.home-assistant.io/docs/api/rest/). An early version, off until you switch the add-on **home** on in the settings. It was tried with a stand-in for Home Assistant, not yet with a real one.

## Set it up

1. In Home Assistant, open your profile, then Security, and make a long-lived access token. It can do whatever you can do there, so keep it to yourself.
2. Put it into an environment variable called `HOME_ASSISTANT_TOKEN` on your PC (search Windows for "environment variables"). TerpPilot never writes the token down.
3. In TerpPilot's folder, write `home.json` into the folder `data/addons-data/home`. `key` is the name of that variable, never the token:

```json
{"address": "http://homeassistant.local:8123", "key": "HOME_ASSISTANT_TOKEN"}
```

Start TerpPilot again. An address outside your own network has to start with `https`. At home `http` works too, but then the token crosses your network without encryption.

## Try it

- "Turn off the office lights." "Dim the desk lamp to 40 percent."
- "Is the garage door open?" Asking changes nothing.
- "Set the bedroom to 20 degrees." "Lower the blinds in the living room."
- "Unlock the front door." It asks you first.

## What it does and does not

- **It reads back.** After a change it looks again, and says so when a device did not do it, is still moving, or does not report back.
- **It asks first** before it unlocks, opens or closes a door, garage or gate, before it changes an alarm or turns the heating on or off, and before it runs a scene or a script. Also before it works a switch or a plug, because nobody knows what hangs on it, and any kind of device it does not know. Lights and fans on or off, dimming, a set temperature, blinds, stopping something that moves, and locking a lock need no yes. A blind that is named like a door or a garage, or stands in a room named like one, does: many a garage door calls itself a shutter. So does a group with anything in it that has to be asked about, and the question names it.
- **It does not guess.** When two things could be meant, it asks which one. After that, or after your no, it leaves them alone until you say something new.
- It knows which room things are in only with an administrator's token. With another one, only their names count.
- It takes no codes. A lock or an alarm that wants one is for Home Assistant itself.
- What it finds stays out of TerpPilot's logs. Your own words are in there, as with any request. What it tells you goes through the brain and the voice you chose, like everything else.
