import Foundation
import Testing
@testable import TerpCore

/// Everything that takes a sentence without a model shares all sentences. Here stands who gets which, so that a new ability cannot take one from an old one unseen.
@Suite struct PhraseCorpus {
    /// Who is asked first. A knack may still pass it on when it sees the window: "delete this" is for the files only while the Finder is in front.
    /// The knack's or reflex's "do", "wait" for a condition, "window" for what is on the screen, "brain" for the rest.
    static func part(_ t: String) -> String {
        if let k = Knacks.asked(t) { return k["do"] ?? "?" }
        if Reflexes.react(t) != nil { return "wait" }
        if Reflexes.parts(t).count > 1 { return "parts" }
        let s = Fake(form + ["Battery", "Calendar", "Weather", "Reminders", "Shortcuts", "Lists", "Files", "Storage", "Clipboard", "Music", "Sound", "Downloads", "Zoom", "Delete", "Follow", "Play"].enumerated().map { Row(id: 10 + $0, kind: .button, label: $1) })
        s.isBrowser = true
        let d = Desk(s); d.apps = ["notes", "safari", "mail", "spotify", "finder", "terminal", "discord", "slack"]
        switch Reflexes.find(t, screen: s, desktop: d, rows: { s.rows }) {
        case .step(let s)?: return s["do"] ?? "?"
        case nil: return "brain"
        default: return "window"
        }
    }
    static func wrong(_ all: [(String, String)]) -> [String] {
        all.flatMap { want, l in l.split(separator: "\n").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }.compactMap { t in let p = part(t); return p == want ? nil : "\(want) -> \(p): \(t)" } }
    }

    static let knacks: [(String, String)] = [
        ("alarm", """
        wake me up at seven
        set an alarm for 6:45
        set an alarm for 5 pm called laundry
        remind me at six to take the pizza out
        remind me tomorrow at 9 to call Sam
        remind me on Friday to call Ada
        remind me every weekday at eight to stretch
        cancel the 6:45 alarm
        snooze
        snooze for ten minutes
        what alarms do I have
        stop reminding me to take my pills
        how long is left on the timer
        open my calendar every weekday at nine
        cancel the reminder to call Sam
        """),
        ("reminders", """
        what's on my house reminders
        add call the plumber to my reminders
        check off call the plumber
        check my reminders for tomorrow
        put water the plants in my house list in Reminders
        """),
        ("notes", """
        make a note in Notes called ideas that says buy a boat
        add solar panels to the note called House plans
        """),
        ("list", """
        add milk to my shopping list
        add milk and eggs to the shopping list
        put bread on my shopping list
        what's on my shopping list
        read my shopping list
        take milk off my shopping list
        make a list called packing
        what lists do I have
        what do I need to buy
        start a packing list with socks
        clear my shopping list
        """),
        ("pin", """
        whenever Maria Lopez comes up, remind me she pays cash
        what notes do I have on Maria
        forget the note on Maria
        """),
        ("weather", """
        what's the weather
        what's the weather tomorrow
        will it rain today
        do I need an umbrella
        when is sunset
        what's the temperature in Paris
        how windy is it in Key West
        I live in Oslo
        weather tomorrow
        """),
        ("files", """
        open my latest screenshot
        open my last download
        where is my last screenshot
        show the PDF I downloaded yesterday
        is my download done
        zip these files
        compress these files
        copy the path of this file
        how big is this folder
        rename this to Budget
        delete this
        duplicate this file
        make a new folder called Drafts on my desktop
        eject the disk
        once the download is finished, open it
        open the download when it's done
        move these files to the trash
        """),
        ("pictures", """
        make these pictures smaller than 2 MB
        convert these photos to jpeg
        combine these pdfs into one
        rotate these pictures to the right
        remove the location from these photos
        compress these photos to 500kb
        compress this PDF
        compress these photos
        """),
        ("space", """
        what's taking up space
        what's filling up my disk
        what is taking up so much space on my mac
        """),
        ("tidy", """
        tidy my downloads
        """),
        ("papers", """
        what does my lease say about pets
        does my lease allow pets
        find the document about the lease
        what is the notice period in my work contract
        """),
        ("snippet", """
        save this as a snippet called my address
        what snippets do I have
        insert the snippet my address
        delete the snippet my address
        """),
        ("clipboard", """
        what's on my clipboard
        clear the clipboard
        what did I copy
        """),
        ("health", """
        why is my mac so slow
        what's using my cpu
        what's using my memory
        is my battery low
        how much battery do I have left
        what's my ip address
        what version of macos is this
        is the printer working
        quit the app that's using the most memory
        """),
        ("software", """
        update everything
        update all my apps
        what apps need updating
        uninstall VLC
        install VLC
        """),
        ("meeting", """
        mute me in Zoom
        mute my mic
        mute my microphone
        turn my camera off
        turn off my camera
        turn my mic on
        leave the meeting
        leave the call
        am I muted
        """),
        ("sound", """
        switch the sound to my headphones
        play sound through the TV
        use my AirPods
        which microphone are you using
        turn my microphone up
        """),
        ("layout", """
        save this layout as streaming
        put back my streaming layout
        restore my work layout
        what layouts do I have
        """),
        ("place", """
        left half
        move this window to the other screen
        make the window smaller
        """),
        ("music", """
        play some jazz
        play some music by Miles Davis
        play the album 1989 by Taylor Swift
        play my gym playlist
        play the song Yes no maybe
        put on some jazz
        what's playing
        what song is this
        pause Spotify
        turn shuffle on
        turn repeat off
        play some lofi
        play me something relaxing
        """),
        ("recap", """
        say that again
        what did I ask you today
        what did you do this morning
        what have you done so far today
        what was the last thing you did
        repeat that
        """),
        ("copyanswer", """
        copy that answer
        copy your answer
        """),
        ("tips", """
        what can you do
        what can I say
        """),
        ("redpen", """
        check this for mistakes
        check my email before I send it
        read it back to me
        """),
        ("browse", """
        no cookies
        reject the cookies
        close the popup
        zoom in
        zoom out
        reopen the last tab
        how many tabs do I have open
        go to the tab with the invoice
        copy the link of this page
        bookmark this page
        """),
        ("quick", """
        what time is it
        what day is it
        what's the date
        what's 5 times 7
        what is 47 times 12
        convert 5 miles to kilometers
        what's 15 percent of 80
        flip a coin
        roll a dice
        how many days until christmas
        what time is it in Tokyo
        spell necessary
        pick a number between 1 and 10
        """),
        ("doctor", """
        check yourself
        run a self check
        """),
        ("shortcut", """
        run my shortcut morning lights
        run the shortcut lights and music
        """),
        ("shortcuts", """
        what shortcuts do I have
        list my shortcuts
        """),
        ("calendar", """
        what's on my calendar
        what's on my calendar tomorrow
        what's my next meeting
        when is my next meeting
        am I free at three
        do I have any meetings today
        tell me five minutes before every meeting
        don't remind me before meetings anymore
        when is the dentist
        """),
        ("event", """
        put lunch with Ada on my calendar for Friday at noon
        """),
    ]
    static let short: [(String, String)] = [
        ("wait", """
        when the stream goes live, open Discord
        as soon as it says Uploaded, open Twitch
        when it says Uploaded, then open Twitch
        open Twitch when it says Uploaded
        press Claim the moment it appears
        when the price drops below 50, tell me
        tell me when the price drops below fifty dollars
        when the weather page says rain, play a sound
        when the download bar is gone, close the window
        as soon as it says Meeting ended, mute the volume
        let me know when the price changes
        """),
        ("pc", """
        turn the volume up
        turn it down
        volume to 40
        set the volume to thirty percent
        mute
        mute the sound
        unmute
        pause
        pause the music
        play the music
        next song
        previous track
        close this tab
        new tab
        next tab
        close this window
        minimize this
        maximize the window
        full screen
        exit full screen
        dark mode
        turn off dark mode
        take a screenshot
        lock my mac
        louder
        """),
        ("timer", """
        set a ten minute timer
        set a timer for ten minutes for the pasta
        timer for 5 minutes
        remind me in ten minutes to check the oven
        """),
        ("undo", """
        undo
        undo that
        take that back
        put it back
        """),
        ("window", """
        go back
        refresh
        refresh the page
        scroll down
        scroll up a bit
        go to the top
        scroll to the bottom
        keep scrolling slowly
        click battery
        click on calendar
        press weather
        click reminders
        click shortcuts
        press lists
        click files
        press storage
        click clipboard
        click music
        click sound
        click downloads
        press zoom
        press delete
        click follow
        hit play
        play
        put this window on the left
        go to notifications
        open notes
        open safari
        open mail
        open spotify
        switch to slack
        go to discord
        launch terminal
        open finder
        go to youtube
        open gmail
        go to google maps
        search for weather
        search for cats
        search for salt and pepper
        search for shopping list
        search youtube for jazz
        search for alarm clocks
        look up battery life on reddit
        google the best pizza
        circle the send button
        where is the send button
        show numbers
        show the grid
        click calendar
        go to weather
        open files
        """),
        ("parts", """
        open notes and write hello
        open Discord and click general
        go to youtube and search for cats
        open safari and go to gmail
        mute the sound and close this tab
        """),
    ]
    static let left: [(String, String)] = [("brain", """
        write a note that says I am late
        reply to this email and say thanks
        summarize this page
        what does this page say
        who wrote this
        what is this about
        explain this error
        translate this into French
        make this sound friendlier
        write an email to Ada about the meeting
        send Ada a message that I'm late
        tell Sam the meeting is at five
        delete this email
        delete the paragraph about the alarm
        remove the reminder icon
        clear the form
        clear the search box
        clear the guest list
        add this to the cart
        add a comment that says nice work
        add a row to the table
        add an emoji
        check the box
        check the first one
        check out
        mark this as read
        mark all as read
        type hello world
        type what time is it
        write what's the weather in the chat
        say hello in the chat
        select all
        select the second row
        rename the layer to background
        rename this channel to general
        make the text bigger
        make the font smaller
        make the picture bigger on the slide
        move the image to the left
        move this email to the archive
        put the picture on the left of the text
        put a title above the table
        save this document as budget
        save this
        save the page as a pdf
        print this
        share this with Ada
        copy this
        copy the first paragraph
        copy this link into the chat
        paste this into the message
        paste it below the title
        download the invoice
        download this video
        upload my resume
        install the extension
        install the update for this plugin
        update my profile picture
        update the title to Budget
        update the spreadsheet with these numbers
        find the cheapest flight to Oslo
        find a hotel in Paris for Friday
        find out who sings this song in the video
        book a table for two at seven
        buy two tickets for the show
        order the usual from the pizza place
        what's the price of this
        what's the total
        how much is this
        how much does this cost in euros
        how long is this video
        how long is the flight
        how many people are in this chat
        how many likes does this have
        how big is the house in the listing
        how old is this post
        when was this posted
        when does the store open
        when does this offer end
        what time does the movie start in the listing
        where is this restaurant
        who is in this meeting
        who sent the last message
        is this a good deal
        is this seller trustworthy
        is there a cheaper one
        compare these two laptops
        play the second video
        play the video about whales
        play the first result
        play chess with me
        play the song at seven
        play a game
        turn on the subtitles
        turn on notifications for this channel
        turn the page
        turn this into a list
        turn this text into a table
        turn off the lights in the game
        use a different color
        use the pen tool
        use the second template
        switch to the pen tool
        switch the language to Spanish
        change the date to Friday
        change my password
        set the date to Friday
        set the color to blue
        set the price to 40
        start a new game
        start the video from the beginning of the fight
        start a meeting with Ada
        join the meeting
        leave a comment
        leave a review with five stars
        leave this group
        mute this conversation
        mute this person
        block this user
        unsubscribe from this list
        read this article to me
        read the comments
        read the second paragraph
        close the deal
        remember my birthday when you see it
        tell me about the weather in this game
        tell me a story
        tell me a joke about cats
        what's the capital of France
        what's the best laptop for a student
        what's the meaning of this word
        what's the difference between these two
        why is the sky blue
        why did the stock drop
        why is this video slow
        how do I cook rice
        how do I get to level five
        draw a house
        draw a circle around the total
        fill in the form
        fill in my name
        sort the table by price
        sort these by date
        filter by price
        open the first link
        open the second email
        open the invoice from Ada
        open that file
        open the settings of this channel
        show me the comments
        show me the cheapest one
        run the tests
        run the build
        run this code
        stop the build
        stop the server
        fix the typo
        fix this bug
        zoom into the map at Oslo
        send it
        post this
        reply yes
        like this post
        accept the invite
        decline the call from Ada
        cancel my subscription
        cancel the order
        cancel the upload
        schedule this post for Friday
        put this on the list of the page
        make a list of the names on this page
        list the prices
        list all the errors on this page
        count the rows
        translate the clipboard to German
        write a list of pros and cons
        write my address here
        write a shopping list in the doc
        make a presentation about whales
        make a chart from this table
        note the price and compare it with Amazon
        this calendar is ugly make it blue
        """)]
    @Test func knacksGetTheirs() { let w = Self.wrong(Self.knacks); #expect(w.isEmpty, "\(w.joined(separator: "\n"))") }
    @Test func shortCommands() { let w = Self.wrong(Self.short); #expect(w.isEmpty, "\(w.joined(separator: "\n"))") }
    @Test func theRestIsForTheBrain() { let w = Self.wrong(Self.left); #expect(w.isEmpty, "\(w.joined(separator: "\n"))") }

    /// 0.3 seconds after these there may still come more, and it would be done with half of it.
    @Test(arguments: ["whenever Maria comes up, remind me she pays", "Whenever Maria Lopez comes up, remind me she pays cash", "remind me tomorrow at five to call", "remind me to call mom at 5", "set an alarm for seven", "make a list called packing", "run the shortcut lights", "play some jazz",
                      "rename this to summer", "zip these files and call them trip", "what's the weather in New", "I live in New York", "save this as a snippet called my", "save this layout as late", "what does my lease say about pets", "pin a note on Acme Corp saying net thirty",
                      "add solar panels to the note called House", "uninstall Visual", "cancel the reminder to call", "check off call the", "zoom in"])
    func waitsForMore(_ t: String) { #expect(!Reflexes.shaped(t)) }
    @Test(arguments: ["what time is it", "what's 5 times 7", "what's the weather", "weather tomorrow", "add milk to my shopping list", "set an alarm for 7 am", "remind me to call mom at 5 pm", "mute me in Zoom", "no cookies", "left half", "what's playing", "play my gym playlist", "open my last download",
                      "what's on my calendar", "say that again", "turn the volume up", "next tab", "why is my mac so slow", "take milk off my shopping list", "clear the clipboard"])
    func isDoneAtOnce(_ t: String) { #expect(Reflexes.shaped(t)) }

    /// Run alone (`--filter PhraseSpeed`) this shows the first call as well: about 8 ms in a debug build.
    @Test func laterCallsAreQuick() {
        Knacks.warm()
        let l = (Self.knacks + Self.short + Self.left).flatMap { $0.1.split(separator: "\n").map(String.init) }, from = Date()
        for t in l { _ = Knacks.asked(t); _ = Reflexes.find(t, screen: nil, desktop: nil) { [] } }
        let each = Date().timeIntervalSince(from) * 1000 / Double(l.count)
        print("PHRASES \(l.count), each \(each) ms")
        #expect(l.count >= 300); #expect(each < 25)          // far below that on a quiet machine. Here thirty others may be building
    }
}
