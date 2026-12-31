"""Save safety for the editor: game-running check, timestamped backups (with restore and pins), the slot 1 lock,
and verified writes. Nothing here writes outside the save folder and the editor's own data folder.
"""
import datetime, glob, hashlib, json, os, re, shutil, subprocess, sys

from . import model

KEEP_BACKUPS = 40                    # unpinned backups kept; pinned ones are never pruned


def sha256(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest().upper()


def find_save_dirs():
    """Every Steam user's SaveGames folder: Documents/My Games/TRIANGLE_STRATEGY/Steam on Windows, the same folder in
    the game's Proton prefix on Linux / Steam Deck (tools/paths.py save_roots)."""
    try:
        import paths
        roots = paths.save_roots()
    except Exception:
        roots = [os.path.join(os.path.expanduser('~'), 'Documents', 'My Games', 'TRIANGLE_STRATEGY', 'Steam')]
    out = []
    for r in roots:
        out += [d for d in glob.glob(os.path.join(r, '*', 'SaveGames')) if os.path.isdir(d)]
    return out


def find_paks_dir():
    try:
        import paths                    # tools/paths.py: TS_PAKS_DIR, tools/local_paths.json, usual Steam folders
        return paths.paks_dir()
    except Exception:
        return ''


GAME_EXE = 'TRIANGLE_STRATEGY'      # TRIANGLE_STRATEGY.exe / TRIANGLE_STRATEGY-Win64-Shipping.exe


def tasklist_running(returncode, stdout):
    """The answer from `tasklist /fo csv /nh`. True also when the command failed or gave no process rows (a correct
    list always has some): then nothing shows that the game is closed."""
    if returncode != 0 or '"' not in (stdout or ''): return True
    return GAME_EXE in stdout.upper()


def game_running(proc='/proc', force_linux=False):
    """True while the game runs. Windows: tasklist. Linux / Steam Deck: the game runs under Proton (Wine), so look for its
    .exe in every process's command line (/proc), skipping this editor's own process. If the check itself fails, answer
    True: the callers then refuse to write, which is the safe side."""
    if os.name == 'nt' and not force_linux:
        try:
            r = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True, errors='replace',
                               creationflags=0x08000000)
        except Exception:
            return True
        return tasklist_running(r.returncode, r.stdout)
    me = os.getpid()
    try:
        pids = [d for d in os.listdir(proc) if d.isdigit()]
    except OSError:
        return True
    for d in pids:
        if int(d) == me: continue
        try:
            cmd = open(os.path.join(proc, d, 'cmdline'), 'rb').read().replace(b'\0', b' ').decode('utf-8', 'replace').upper()
        except OSError:
            continue
        if GAME_EXE + '.EXE' in cmd or GAME_EXE + '-WIN64-SHIPPING' in cmd:
            return True
    return False


def other_slots(save_dir, path):
    """The slot files of save_dir without the open one. realpath: "Open file..." can give the open slot with other
    slashes or letter case on Windows, or through a link."""
    real = lambda p: os.path.normcase(os.path.realpath(p))
    return [fn for fn in model.SLOT_FILES if real(os.path.join(save_dir, fn)) != real(path)]


def open_folder(path):
    """Show a folder in the desktop's file manager (Explorer, Dolphin on Steam Deck, Finder)."""
    if os.name == 'nt':
        os.startfile(path)
    else:
        subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', path])


class Safety:
    def __init__(self, data_dir, protected_sha=model.PROTECTED_SLOT1_SHA256):
        self.data_dir = data_dir
        self.backup_dir = os.path.join(data_dir, 'backups')
        os.makedirs(self.backup_dir, exist_ok=True)
        self.protected_sha = protected_sha.upper()
        self.slot1_unlocked = False          # per write: the UI asks, then sets it for one write

    # ---- slot 1 lock
    def is_locked(self, path):
        """Slot 1 by name, or a byte copy of the protected save outside the game's slots (a backup copy). Another game
        slot holding a copy (Copy to slot) is not locked: slot 1 still has the original, and that copy is where edits go."""
        name = os.path.basename(path)
        if name == 'TRIANGLE_STRATEGY-SaveData_0.sav': return True
        if re.fullmatch(r'TRIANGLE_STRATEGY-SaveData_\d+\.sav', name): return False
        try:
            return os.path.isfile(path) and sha256(path) == self.protected_sha
        except OSError:
            return False

    @staticmethod
    def is_game_save_location(path):
        """True for a game save file name (TRIANGLE_STRATEGY-*.sav) or any path inside a game SaveGames folder: those
        must only be written by write()/restore() (lock, game check, backup, verify)."""
        name = os.path.basename(path)
        if name.upper().startswith('TRIANGLE_STRATEGY-') and name.lower().endswith('.sav'): return True
        d = os.path.normcase(os.path.abspath(os.path.dirname(path)))
        for sd in find_save_dirs():
            sd = os.path.normcase(os.path.abspath(sd))
            if d == sd or d.startswith(sd + os.sep): return True
        parts = [p.upper() for p in d.split(os.sep)]
        return 'SAVEGAMES' in parts and 'TRIANGLE_STRATEGY' in parts

    def locked_reason(self, path):
        if not self.is_locked(path): return ''
        if os.path.basename(path) == 'TRIANGLE_STRATEGY-SaveData_0.sav':
            return 'Slot 1 is locked to keep your main save safe. You can unlock it for a single write.'
        return ('This file is an exact copy of your protected slot 1 save, so it is locked too. '
                'You can unlock it for a single write.')

    # ---- where Write to slot may write
    def in_backups(self, path):
        """True for a path in the editor's backup folder (also through a link). Nothing may write there: a changed
        backup no longer agrees with its manifest, and then Restore refuses it."""
        d = os.path.normcase(os.path.realpath(self.backup_dir))
        return os.path.normcase(os.path.realpath(path)).startswith(d + os.sep)

    def write_refusal(self, path):
        """Why Write to slot can't write to this file, or ''."""
        if self.in_backups(path):
            return ('This file is in the editor\'s backup folder. A backup is never changed, so it stays good for a restore.\n\n'
                    'Use "Copy to slot…" to put the edited save into a slot, or "Save copy as…".')
        if os.path.basename(path) not in model.SLOT_FILES:
            return (f'{os.path.basename(path)} is not one of the game\'s save slots.\n\n'
                    'Use "Copy to slot…" to put the edited save into a slot, or "Save copy as…".')
        return ''

    # ---- backups
    @staticmethod
    def is_save_folder(path):
        """True for a SaveGames folder of the game: a backup copies all its files (the Steam files too). From any other
        folder (a save opened from Downloads, for example) a backup takes only the .sav files."""
        real = lambda p: os.path.normcase(os.path.realpath(p))
        return (os.path.basename(os.path.normpath(path)).upper() == 'SAVEGAMES'
                or real(path) in [real(d) for d in find_save_dirs()])

    def backup(self, save_dir, reason, pin=False, keep=None):
        """Copy the save folder to a new backup folder and return its path. After an error (a full disk, for example) the
        new folder is removed: without a manifest nothing would list or prune it."""
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        dest = os.path.join(self.backup_dir, stamp + ('-pin' if pin else ''))
        n = 1
        while os.path.exists(dest): dest = f'{dest}_{n}'; n += 1
        os.makedirs(dest)
        try:
            manifest = {'reason': reason, 'from': save_dir, 'files': {}}
            every = self.is_save_folder(save_dir)
            for f in sorted(os.listdir(save_dir)):
                src = os.path.join(save_dir, f)
                if os.path.isfile(src) and (every or f.lower().endswith('.sav')):
                    shutil.copy2(src, os.path.join(dest, f))
                    h1, h2 = sha256(src), sha256(os.path.join(dest, f))
                    if h1 != h2: raise IOError(f'backup copy of {f} does not match')
                    manifest['files'][f] = h1
            # A temporary name first: after a power loss there is no cut manifest.json.
            tmp = os.path.join(dest, 'manifest.tmp')
            with open(tmp, 'w') as f:
                json.dump(manifest, f, indent=1); f.flush(); os.fsync(f.fileno())
            os.replace(tmp, os.path.join(dest, 'manifest.json'))
        except BaseException:
            shutil.rmtree(dest, ignore_errors=True)
            raise
        self.prune(keep)
        return dest

    def list_backups(self):
        """The backups that have a manifest, newest first. One with a manifest that can't be read is listed as `damaged`:
        its save files can still be good, so prune keeps it, and it does not stop the work with the others."""
        out = []
        for d in sorted(os.listdir(self.backup_dir), reverse=True):
            p = os.path.join(self.backup_dir, d)
            m = os.path.join(p, 'manifest.json')
            if os.path.isdir(p) and os.path.exists(m):
                try:
                    with open(m) as f: info = dict(json.load(f), damaged=False)
                except (OSError, ValueError, TypeError):
                    info = {'reason': '(damaged: its manifest.json cannot be read, so Restore cannot check its files)',
                            'files': {}, 'damaged': True}
                out.append({**info, 'name': d, 'path': p, 'pinned': '-pin' in d})
        return out

    def prune(self, keep=None):
        """Drop unpinned backups beyond KEEP_BACKUPS, oldest first, never a damaged one (it may need a look first) or the
        one in `keep` (a restore's source)."""
        keep = os.path.normcase(os.path.abspath(keep)) if keep else None
        unpinned = [b for b in self.list_backups() if not b['pinned'] and not b['damaged']]
        for b in unpinned[KEEP_BACKUPS:]:
            if keep and os.path.normcase(os.path.abspath(b['path'])) == keep: continue
            shutil.rmtree(b['path'], ignore_errors=True)

    def pin(self, backup_path):
        if '-pin' in backup_path: return backup_path
        new = backup_path + '-pin'; os.rename(backup_path, new); return new

    @staticmethod
    def manifest_hash(backup_path, filename):
        """The SHA-256 of filename that the manifest of the backup records. IOError if the manifest has no hash for it."""
        try:
            with open(os.path.join(backup_path, 'manifest.json')) as f:
                return json.load(f)['files'][filename].upper()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise IOError(f'the manifest of the backup has no hash for {filename}, so the backup cannot be checked. '
                          'Nothing was changed.') from None

    def restore(self, backup_path, filename, save_dir):
        try:
            if game_running(): raise RuntimeError('Close the game first: it can overwrite a restored save.')
            src = os.path.join(backup_path, filename)
            dst = os.path.join(save_dir, filename)
            if self.in_backups(dst): raise PermissionError('The save folder is a backup. Pick the game\'s save folder first.')
            if self.is_locked(dst) and not self.slot1_unlocked: raise PermissionError(self.locked_reason(dst))
            data = open(src, 'rb').read()            # read first: the backup below must never prune the source
            want = self.manifest_hash(backup_path, filename)
            # Compare the file with its hash in the manifest before any change. A damaged backup must not replace the save.
            if hashlib.sha256(data).hexdigest().upper() != want:
                raise IOError(f'{filename} in the backup does not match the hash in its manifest: the backup is damaged. '
                              'Nothing was changed.')
            self.backup(save_dir, f'before restoring {filename} from {os.path.basename(backup_path)}', keep=backup_path)
            tmp = dst + '.tsmod_tmp'
            open(tmp, 'wb').write(data)
            os.replace(tmp, dst)
            if sha256(dst) != want: raise IOError('restored file does not match the backup')
        finally:
            self.slot1_unlocked = False             # the unlock is for one attempt, whatever happens

    # ---- writing
    @staticmethod
    def file_hash(path):
        """The SHA-256 of the file as it is now, or '' when there is no file."""
        try:
            return sha256(path)
        except FileNotFoundError:
            return ''

    def slot_change(self, save, path):
        """Is the file still the one that `save` was opened from? '' if it is, else 'changed' (the game or Steam Cloud
        saved to it since) or 'missing'."""
        now = self.file_hash(path)
        if not now: return 'missing'
        return '' if now == hashlib.sha256(save.data).hexdigest().upper() else 'changed'

    @staticmethod
    def overwrite_question(change, slot, now, opened):
        """The question before a write over a slot that changed since it was opened. now, opened: 1 line for each save."""
        if change == 'missing':
            return (f'{slot} is no longer in the save folder. It was deleted or moved after you opened it here.\n\n'
                    f'Opened here:\n  {opened}\n\nWrite the save you opened, plus your edits, back to {slot}?')
        return (f'{slot} CHANGED after you opened it here (the game or Steam Cloud saved to it).\n\n'
                f'In the slot now:\n  {now}\n\nOpened here:\n  {opened}\n\n'
                'Your edits are on the save you opened. If you write it, it replaces the save that is in the slot now, '
                'and that progress is then only in the Backups tab (as a pinned backup).\n\n'
                'To keep what is in the slot now, answer No, then use "Discard changes" to open it and make the edits '
                f'again.\n\nReplace what is in {slot} now?')

    def write(self, save, dest_path, expect=None, pin=False):
        """Write an edited save: game closed, slot lock, full-folder backup, write, re-read and verify.
        expect: the file_hash() of the target when the user agreed to the write. If the file changed after that,
        nothing is replaced. pin: keep the backup forever (the write replaces progress that is newer than the save)."""
        try:
            if self.in_backups(dest_path): raise PermissionError(self.write_refusal(dest_path))
            if game_running(): raise RuntimeError('The game is running. Close it first, or it may overwrite the save.')
            if self.is_locked(dest_path) and not self.slot1_unlocked: raise PermissionError(self.locked_reason(dest_path))
            save_dir = os.path.dirname(dest_path)
            blob = save.encoded()
            tmp = dest_path + '.tsmod_tmp'
            open(tmp, 'wb').write(blob)
            try:
                model.Save(tmp)                          # full parse: raises if the structure is broken
            except (Exception, SystemExit) as e:         # tsunits reports layout problems as SystemExit
                os.remove(tmp)
                raise model.ParseError(f'the edited save does not parse: {e}') from None
            try:
                bdir = self.backup(save_dir, f'before writing {os.path.basename(dest_path)}', pin=pin)
                if expect is not None and self.file_hash(dest_path) != expect:
                    raise RuntimeError(f'{os.path.basename(dest_path)} changed during the write (the game or Steam Cloud '
                                       'saved to it). Try again to see what is in the slot now.')
                os.replace(tmp, dest_path)
            except BaseException:
                if os.path.exists(tmp): os.remove(tmp)   # do not keep the temp file in the save folder after an error
                raise
        finally:
            self.slot1_unlocked = False                  # the unlock is for one attempt, whatever happens
        if sha256(dest_path) != hashlib.sha256(blob).hexdigest().upper(): raise IOError('written file does not match')
        model.Save(dest_path)
        return bdir
