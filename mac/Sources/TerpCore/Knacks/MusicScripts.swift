import Foundation

/// The AppleScripts of `MusicKnack`. All of them are constants: what varies comes as arguments to `on run argv`, and nothing is ever pasted into one.
/// Each looks first whether the app runs, because just asking an app something would start it.
enum MusicScripts {
    static func now(_ app: MusicApp) -> String { app == .music ? nowMusic : nowSpotify }
    static func control(_ app: MusicApp) -> String { app == .music ? controlMusic : controlSpotify }

    // Since macOS 26 Music does not always say which song it is, for instance when it streams one that is not in the library.
    private static let nowMusic = """
    on run argv
        set sep to character id 31
        if application id "com.apple.Music" is not running then return "off"
        tell application id "com.apple.Music"
            if player state is stopped then return "stopped"
            set theState to "paused"
            if player state is playing then set theState to "playing"
            try
                set theTrack to current track
                return theState & sep & (name of theTrack) & sep & (artist of theTrack) & sep & (album of theTrack)
            on error
                return theState
            end try
        end tell
    end run
    """
    private static let nowSpotify = """
    on run argv
        set sep to character id 31
        if application id "com.spotify.client" is not running then return "off"
        tell application id "com.spotify.client"
            if player state is stopped then return "stopped"
            set theState to "paused"
            if player state is playing then set theState to "playing"
            try
                set theTrack to current track
                return theState & sep & (name of theTrack) & sep & (artist of theTrack) & sep & (album of theTrack)
            on error
                return theState
            end try
        end tell
    end run
    """

    /// What, and for some of them a value or "get". Gives how it was and how it is.
    private static let controlMusic = """
    on run argv
        set sep to character id 31
        set theAct to item 1 of argv
        set theValue to item 2 of argv
        if application id "com.apple.Music" is not running then return "off"
        tell application id "com.apple.Music"
            if theAct is "play" then
                play
            else if theAct is "pause" then
                pause
            else if theAct is "next" then
                next track
            else if theAct is "previous" then
                previous track
            else if theAct is "volume" then
                set wasIt to sound volume
                if theValue is not "get" then set sound volume to (theValue as integer)
                return (wasIt as text) & sep & (sound volume as text)
            else if theAct is "shuffle" then
                set wasIt to shuffle enabled
                if theValue is not "get" then set shuffle enabled to (theValue is "on")
                return (wasIt as text) & sep & (shuffle enabled as text)
            else if theAct is "repeat" then
                set wasIt to "off"
                if song repeat is one then set wasIt to "one"
                if song repeat is all then set wasIt to "all"
                if theValue is "off" then set song repeat to off
                if theValue is "one" then set song repeat to one
                if theValue is "all" then set song repeat to all
                set isIt to "off"
                if song repeat is one then set isIt to "one"
                if song repeat is all then set isIt to "all"
                return wasIt & sep & isIt
            else if theAct is "like" then
                set theTrack to current track
                set wasIt to favorited of theTrack
                if theValue is not "get" then set favorited of theTrack to (theValue is "on")
                return (wasIt as text) & sep & (favorited of theTrack as text)
            end if
        end tell
        return ""
    end run
    """
    private static let controlSpotify = """
    on run argv
        set sep to character id 31
        set theAct to item 1 of argv
        set theValue to item 2 of argv
        if application id "com.spotify.client" is not running then return "off"
        tell application id "com.spotify.client"
            if theAct is "play" then
                play
            else if theAct is "pause" then
                pause
            else if theAct is "next" then
                next track
            else if theAct is "previous" then
                previous track
            else if theAct is "volume" then
                set wasIt to sound volume
                if theValue is not "get" then
                    set sound volume to (theValue as integer)
                    delay 0.2
                end if
                return (wasIt as text) & sep & (sound volume as text)
            else if theAct is "shuffle" then
                set wasIt to shuffling
                if theValue is not "get" then
                    set shuffling to (theValue is "on")
                    delay 0.2
                end if
                return (wasIt as text) & sep & (shuffling as text)
            else if theAct is "repeat" then
                set wasIt to "off"
                if repeating then set wasIt to "all"
                if theValue is not "get" then
                    set repeating to (theValue is "all")
                    delay 0.2
                end if
                set isIt to "off"
                if repeating then set isIt to "all"
                return wasIt & sep & isIt
            end if
        end tell
        return ""
    end run
    """

    /// The whole library in columns, so that names are compared here, where accents and signs can be forgiven.
    static let library = """
    on glue(theList)
        set oldOnes to AppleScript's text item delimiters
        set AppleScript's text item delimiters to (character id 30)
        set theText to theList as text
        set AppleScript's text item delimiters to oldOnes
        return theText
    end glue
    on run argv
        set sep to character id 29
        with timeout of 35 seconds
            tell application id "com.apple.Music"
                set listIDs to persistent ID of every playlist
                set listNames to name of every playlist
                set ownID to persistent ID of library playlist 1
                set theIDs to {}
                set theNames to {}
                set theArtists to {}
                set theAlbums to {}
                set theGenres to {}
                set theDiscs to {}
                set theNumbers to {}
                if (count of tracks of library playlist 1) > 0 then
                    set theIDs to persistent ID of every track of library playlist 1
                    set theNames to name of every track of library playlist 1
                    set theArtists to artist of every track of library playlist 1
                    set theAlbums to album of every track of library playlist 1
                    set theGenres to genre of every track of library playlist 1
                    set theDiscs to disc number of every track of library playlist 1
                    set theNumbers to track number of every track of library playlist 1
                end if
            end tell
        end timeout
        return ownID & sep & glue(listIDs) & sep & glue(listNames) & sep & glue(theIDs) & sep & glue(theNames) & sep & glue(theArtists) & sep & glue(theAlbums) & sep & glue(theGenres) & sep & glue(theDiscs) & sep & glue(theNumbers)
    end run
    """

    /// "list" and an ID, "track" and an ID, or "mix", the ID of the last Terp Mix or "none", and place and ID of each song.
    /// Music lets no other app fill its queue. A list of its own is the only way to have more than one song play after another.
    /// It is only ever emptied if it has both the ID that was kept and the name, so no list of the user's is touched.
    static let play = """
    on run argv
        set theKind to item 1 of argv
        set theID to item 2 of argv
        with timeout of 35 seconds
            tell application id "com.apple.Music"
                if theKind is "list" then
                    play (first playlist whose persistent ID is theID)
                    return theID
                else if theKind is "track" then
                    play (first track of library playlist 1 whose persistent ID is theID)
                    return theID
                end if
                set theMix to missing value
                if theID is not "none" then
                    try
                        set theMix to (first user playlist whose persistent ID is theID)
                        if name of theMix is not "Terp Mix" then set theMix to missing value
                    on error
                        set theMix to missing value
                    end try
                end if
                if theMix is missing value then
                    set theMix to (make new user playlist with properties {name:"Terp Mix"})
                else if (count of tracks of theMix) > 0 then
                    delete every track of theMix
                end if
                repeat with i from 3 to (count of argv) by 2
                    try
                        set theTrack to track ((item i of argv) as integer) of library playlist 1
                        if persistent ID of theTrack is (item (i + 1) of argv) then duplicate theTrack to theMix
                    end try
                end repeat
                if (count of tracks of theMix) > 0 then play theMix
                return persistent ID of theMix
            end tell
        end timeout
    end run
    """
}
