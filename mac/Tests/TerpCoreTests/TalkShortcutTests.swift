import Carbon.HIToolbox
import Testing
@testable import TerpCore

@Suite struct TalkShortcutTests {
    @Test func explicitRetryReclaimsTheSameKeyAndReportsAFailedClaim() {
        var released: [Int] = [], claims = 0
        let b = HotKeyBinding<Int> { released.append($0); return true }
        b.select(1) { 10 }
        let refreshed = b.select(1, refresh: true) { claims += 1; return 11 }
        #expect(refreshed && released == [10] && claims == 1 && b.active == 1)
        let failed = b.select(1, refresh: true) { claims += 1; return nil }
        #expect(!failed && released == [10, 11] && claims == 2 && b.active == nil)
        let next = b.select(1, refresh: true) { 12 }
        #expect(next && b.active == 1)
    }

    @Test func retryNeverDropsTheFallbackKeyOrDoublesARegistration() {
        var released: [Int] = [], claims = 0
        let b = HotKeyBinding<Int> { released.append($0); return false }
        b.select(2) { 21 }
        let unavailable = b.select(5, refresh: true) { claims += 1; return nil }
        #expect(!unavailable && claims == 1 && released.isEmpty && b.active == 2)
        let failed = b.select(2, refresh: true) { claims += 1; return 22 }
        #expect(!failed && claims == 1 && released == [21] && b.active == 2)
    }

    @Test func returnOnlyAfterTheLoginIsActiveAwakeAndUnlocked() {
        var state = TalkKeyState()
        let started = state.press(at: 10)
        #expect(started && state.down)
        state.suspend(.lock)
        state.suspend(.sleep)
        state.suspend(.session)
        state.suspend(.sleep)
        let late = state.release(at: 12)
        #expect(!state.available && !state.down && late == nil)
        let woke = state.resume(.sleep)
        let active = state.resume(.session)
        let stray = state.press(at: 13)
        #expect(!woke && !active && !stray && !state.down)
        let unlocked = state.resume(.lock)
        let duplicate = state.resume(.lock)
        #expect(unlocked && !duplicate && state.available && !state.down)
        let stale = state.release(at: 14)
        #expect(stale == nil)
    }

    @Test func aLateReleaseDoesNotFinishAFreshCall() throws {
        var state = TalkKeyState()
        _ = state.press(at: 1)
        state.discard()
        let old = state.release(at: 5)
        #expect(old == nil)
        let pressed = state.press(at: 8)
        let stale = state.release(at: 7)
        let repeated = state.press(at: 8.125)
        #expect(pressed && state.down && !repeated && stale == nil)
        let tap = state.release(at: 8.25)
        #expect(tap == 0.25 && !state.down)
        _ = state.press(at: 9)
        let hold = state.release(at: 10.5)
        #expect(hold == 1.5 && !state.down)
    }

    @Test func savedIndicesKeepTheirPhysicalKeys() {
        let keys = TalkShortcut.choices
        #expect(keys.map { $0.name } == ["⌃⌥L", "⌥Space", "⌃⌥Space", "⇧⌘J", "F6", "⇧⌘Space", "⌃⌥J"])
        #expect(keys.map { $0.code } == [kVK_ANSI_L, kVK_Space, kVK_Space, kVK_ANSI_J, kVK_F6, kVK_Space, kVK_ANSI_J])
        let both = controlKey | optionKey, shifted = shiftKey | cmdKey
        #expect(keys.map { $0.mods } == [both, optionKey, both, shifted, 0, shifted, both])
    }

    @Test func aCollisionAtLaunchLeavesTalkUnboundUntilRetry() {
        var tries = 0
        let binding = HotKeyBinding<Int> { _ in true }
        let failed = binding.select(3) { tries += 1; return nil }
        #expect(!failed && binding.active == nil && tries == 1)
        let retried = binding.select(3) { tries += 1; return 10 }
        #expect(retried && binding.active == 3 && tries == 2)
    }

    @Test func onlyAWorkingReplacementReleasesTheOriginal() {
        var events: [String] = []
        let binding = HotKeyBinding<Int> { events.append("release \($0)"); return true }
        binding.select(0) { events.append("take 10"); return 10 }
        let failed = binding.select(5) { events.append("busy"); return nil }
        #expect(!failed && binding.active == 0 && events == ["take 10", "busy"])
        let restored = binding.select(0) { events.append("duplicate"); return nil }
        #expect(restored && binding.active == 0)
        binding.select(5) { events.append("take 11"); return 11 }
        #expect(binding.active == 5 && events == ["take 10", "busy", "take 11", "release 10"])
    }

    @Test func failedReleaseRollsBackAndTeardownDropsTheSurvivor() {
        var released: [Int] = []
        var binding: HotKeyBinding<Int>? = HotKeyBinding { handle in
            released.append(handle)
            return released.count != 1
        }
        binding?.select(4) { 20 }
        let switched = binding?.select(6) { 21 }
        #expect(switched == false && binding?.active == 4 && released == [20, 21])
        binding = nil
        #expect(released == [20, 21, 20])
    }

    @Test func doctorNeverRecommendsAnUnavailableKeyForSpeechSetup() {
        var facts = Doctor.Facts()
        facts.shortcut = false
        facts.shortcutName = "F6"
        facts.model = false
        let checks = Doctor.checks(facts)
        #expect(checks.contains { $0.name == "Shortcut" && !$0.ok && $0.seen == "F6" })
        #expect(checks.contains { $0.name == "Speech recognition" && $0.fix.contains("Talk") && !$0.fix.contains("F6") })
    }
}
