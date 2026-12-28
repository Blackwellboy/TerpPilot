"""Locks on parts of a file, as Linux has them for one opened file: they hold against other programs, and against the same one when it opens the file again.
Only a lock is kept out by them. On Windows a program that reads or writes there is, too."""
import errno, fcntl, os, struct, time
import windows

OFD_SETLK = getattr(fcntl, "F_OFD_SETLK", 37)          # Python has the name for it only when it was built with a new enough Linux
LK_UNLCK, LK_LOCK, LK_NBLCK, LK_RLCK, LK_NBRLCK = range(5)


def locking(fd, mode, nbytes):
    ask = lambda kind: fcntl.fcntl(fd, OFD_SETLK, struct.pack("hhqqi4x", kind, os.SEEK_SET, os.lseek(fd, 0, os.SEEK_CUR), nbytes, 0))
    if mode == LK_UNLCK: return ask(fcntl.F_UNLCK) and None
    for n in range(10 if mode in (LK_LOCK, LK_RLCK) else 1):          # Windows tries ten times, a second apart
        if n: time.sleep(1)
        try: ask(fcntl.F_WRLCK); return
        except (BlockingIOError, PermissionError): pass
    raise OSError(errno.EDEADLK, "Resource deadlock avoided") if mode in (LK_LOCK, LK_RLCK) else PermissionError(errno.EACCES, "Permission denied")


get_osfhandle, open_osfhandle, getwch, getch, kbhit, putwch, setmode = (windows.only("msvcrt." + x) for x in "get_osfhandle open_osfhandle getwch getch kbhit putwch setmode".split())
