import Testing
@testable import TerpCore

@Suite struct VoiceSpeedCommands {
    @Test func parsesRelativeAndAbsoluteSpeeds() {
        #expect(Words.voiceSpeed("could you speak 1.25 faster?", current: 1.0) == 1.25)
        #expect(Words.voiceSpeed("speak 1.25 faster", current: 1.25) == 1.55)
        #expect(Words.voiceSpeed("speak 20% faster", current: 1.0) == 1.20)
        #expect(Words.voiceSpeed("talk 25% slower", current: 1.0) == 0.75)
        #expect(Words.voiceSpeed("speak faster", current: 1.0) == 1.15)
        #expect(Words.voiceSpeed("Hey Terp, speak a little slower, please.", current: 1.0) == 0.85)
        #expect(Words.voiceSpeed("talk slower", current: 1.0) == 0.85)
        #expect(Words.voiceSpeed("slow down your voice", current: 1.0) == 0.85)
        #expect(Words.voiceSpeed("speed up your voice", current: 1.0) == 1.15)
        #expect(Words.voiceSpeed("set voice speed to 1.5", current: 1.0) == 1.50)
        #expect(Words.voiceSpeed("set voice speed to 2", current: 1.0) == 2.00)
        #expect(Words.voiceSpeed("set your voice speed to 125%", current: 1.0) == 1.25)
        #expect(Words.voiceSpeed("speech rate 1.25", current: 1.0) == 1.25)
        #expect(Words.voiceSpeed("speak at 1.5", current: 1.0) == 1.50)
        #expect(Words.voiceSpeed("speak 1.5x", current: 1.0) == 1.50)
        #expect(Words.voiceSpeed("speak at 2x", current: 1.0) == 2.00)
        #expect(Words.voiceSpeed("reset voice speed", current: 1.50) == 1.0)
        #expect(Words.voiceSpeed("speak at normal speed", current: 1.50) == 1.0)
    }

    @Test(arguments: [
        "read page 2",
        "read me the first 2 emails",
        "read faster",
        "answer question 2",
        "talk to 2 people",
        "talk at 2",
        "speak at 2pm",
        "voice memo 2",
        "speed up the voice memo",
        "play this talk at 1.5x",
        "play the talk faster",
        "talk to John about 1.5x growth",
        "tell me how to speak faster",
        "write a speech about faster trains",
        "speak faster and open Mail",
        "reset speed",
        "open Safari",
    ]) func ignoresNonVoiceSpeedRequests(_ phrase: String) {
        #expect(Words.voiceSpeed(phrase, current: 1.0) == nil)
    }

    @Test(arguments: [
        "read page 2", "read me the first 2 emails", "read page 1", "read page 150", "Read section 1.5.", "read this 2 times", "read this slower", "open Safari and read page 2", "never mind, read page 1",
        "answer question 2", "answer in 1 sentence", "answer Sam that I need 2 hours", "what's the answer to 2 times 2", "respond to the first 2 messages", "mark the first 2 emails as read",
        "text Sam let's talk at 3", "talk at 2 pm", "speak at 2", "remind me to talk to Sam at 2", "I speak 2 languages", "open voice memo 2", "join voice channel 1", "set the voice volume to 80 percent",
        "play the video at normal speed", "go back to normal speed", "normal speed", "what is the normal speed of a heartbeat", "reset speed test",
        "how can I read faster", "tell Ben to speak slower", "remind me to speak slower", "when I say talk slower, open Notes", "type speak faster", "don't speak faster", "scroll slower while I read",
        "play the voice memo faster", "set the voice speed in CapCut to 1.5", "what is voice speed 1.5", "faster", "slow down", "speed up", "don't talk for 2 minutes", "talk to me again in 2 minutes", "you can talk normally again",
    ])
    func leavesOtherRequestsAlone(_ t: String) { #expect(Words.voiceSpeed(t, current: 1.0) == nil) }

    @Test(arguments: [
        ("Speak faster.", 1.15), ("hey Terp, talk a little bit faster please", 1.15), ("read to me faster", 1.15), ("speed up your voice", 1.15), ("speed your voice up", 1.15), ("increase the voice speed", 1.15), ("you’re talking too slowly", 1.15),
        ("speak more slowly", 0.85), ("slow down when you talk", 0.85), ("make your voice slower", 0.85), ("you talk too fast", 0.85), ("stop talking so fast", 0.85), ("voice speed down", 0.85),
        ("speak 10% faster", 1.1), ("talk 20 percent slower", 0.8), ("speak faster by 50 percent", 1.5), ("decrease the voice speed by 20 percent", 0.8), ("speak 1.5x faster", 1.5), ("speak twice as fast", 2.0), ("speak at half speed", 0.75),
        ("voice speed 1.5", 1.5), ("speak at 1.5×", 1.5), ("Speak at 1.5.", 1.5), ("set the speech rate to 150 percent", 1.5), ("set the speed of your voice to 1.25", 1.25), ("speak at 1.5 times normal speed", 1.5),
        ("speak normally", 1.0), ("talk at normal speed", 1.0), ("set the voice speed back to normal", 1.0), ("normal voice speed", 1.0),
    ])
    func hearsOtherWaysToAsk(_ t: String, _ want: Double) { #expect(Words.voiceSpeed(t, current: 1.0) == want) }

    @Test func staysWithinItsRange() {
        #expect(Words.voiceSpeed("speak faster", current: 2.0) == 2.0); #expect(Words.voiceSpeed("speak slower", current: 0.75) == 0.75)
        #expect(Words.voiceSpeed("set voice speed to 3", current: 1.0) == 2.0); #expect(Words.voiceSpeed("set voice speed to 0.5", current: 1.0) == 0.75)
        #expect(Words.voiceSpeed("voice speed 0", current: 1.0) == nil); #expect(Words.voiceSpeed("voice speed 40", current: 1.0) == 0.75)
    }
}
