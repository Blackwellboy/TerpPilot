import Foundation

/// One thing to say, for the page "What you can say".
public struct Saying: Identifiable, Equatable, Sendable {
    public let text: String
    /// Understood by the app itself. A test holds every one of these to it.
    public let free: Bool
    public var id: String { text }
}

/// Examples for everything Terp can do. A new ability gets its line here, and a test fails until it has one.
public enum Sayings {
    public struct Group: Identifiable, Equatable, Sendable {
        public let title: String, all: [Saying]
        public var id: String { title }
    }

    public static let groups: [Group] = [
        group("Apps and windows", ["Open Calculator", "Safari left, Notes right", "Put this window in the top left corner", "Full screen", "Save this layout as my streaming setup", "Put up my streaming setup", "Quit Music"]),
        group("In the window in front", ["Press Save", "Show numbers", "Show the grid", "Where is the search field?", "How do I export this?", "Scroll down until you see the refund policy", "What changed since I last looked?"],
              brain: ["What does this page say about returns?", "Add an order for Ada, two brass gears, high priority"]),
        group("Web and video", ["Search YouTube for lofi", "New tab", "Go to the tab with the invoice", "Reopen the closed tab", "Reject all cookies", "Zoom in", "Copy the link of this page", "Skip ahead 30 seconds", "Jump to 2:30", "Skip the ad"]),
        group("Timers and alarms", ["Set a timer for ten minutes", "Remind me in ten minutes to call mom", "Wake me at half past six", "Remind me every Monday at 6 pm to go to the gym", "Every weekday at nine, open my calendar", "What alarms do I have?", "How long is left on the timer?"]),
        group("Waiting for something", ["Tell me when this is done", "As soon as it says Uploaded, open Calculator", "Open the download when it is there"]),
        group("Calendar, lists and notes", ["What does my day look like?", "When is my next meeting?", "Add milk and eggs to my shopping list", "What's on my shopping list?", "Put in Reminders: pay rent on the first", "What's overdue in Reminders?", "Make a note in Notes called ideas that says buy a boat"]),
        group("Music and sound", ["Turn the volume to 30", "Pause", "Next song", "What song is this?", "Like this song", "Play sound through the TV", "Use my AirPods as the microphone"]),
        group("Calls", ["Mute my microphone", "Turn off my camera", "Raise my hand", "Leave the call"]),
        group("Files and papers", ["Open my latest screenshot", "Show the PDF I downloaded yesterday", "Zip the selected files and call it Trip Photos", "Clean up my downloads", "What is eating my space", "Make these small enough to send", "Make a PDF out of these pictures", "What does my lease say about pets?"]),
        group("Writing", ["Start dictation", "Check this before I send it", "How many words did I write", "Read it back to me", "Save this as a snippet called my address", "Type my address", "What's on my clipboard?"],
              brain: ["Make this friendlier"]),
        group("Your Mac", ["What needs updating?", "Install VLC", "Why is my Mac slow?", "How much battery do I have left", "Dark mode", "Take a screenshot", "Run my shortcut Morning Lights"],
              brain: ["How big is my music folder?"]),
        group("Quick answers", ["What's the weather?", "Do I need an umbrella tomorrow?", "What time is it in Tokyo?"],
              brain: ["Have an agent compare the three best standing desks", "Draw me a flowchart of how a refund works"]),
        group("Terp itself", ["Stop", "Undo that", "What did you just do?", "Say that again", "Is everything working?", "Quiet mode", "When I say stream mode, open Calculator and mute the sound", "Remember that my mom's birthday is on the 4th of May", "Never look at Chase", "What's private?", "What leaves this Mac?", "Forget the last ten minutes"]),
    ]
    private static func group(_ title: String, _ free: [String], brain: [String] = []) -> Group {
        Group(title: title, all: free.map { Saying(text: $0, free: true) } + brain.map { Saying(text: $0, free: false) })
    }

    public static func label(_ text: String, language: Tongue) -> String {
        language == .fr ? french[text] ?? text : text
    }

    /// The groups with only what has all of these words, in any order. The title of a group counts for all that is in it.
    public static func with(_ words: String, language: Tongue = .en) -> [Group] {
        return groups.compactMap { g in
            let title = label(g.title, language: language)
            let some = g.all.compactMap { s -> Saying? in
                let text = label(s.text, language: language)
                guard Seek.has(words, in: title + " " + text) else { return nil }
                return Saying(text: text, free: s.free)
            }
            return some.isEmpty ? nil : Group(title: title, all: some)
        }
    }
}

/// How the search boxes look for words.
public enum Seek {
    public static func has(_ words: String, in text: String) -> Bool {
        words.split(whereSeparator: \.isWhitespace).allSatisfy { text.range(of: $0, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
    }
}
