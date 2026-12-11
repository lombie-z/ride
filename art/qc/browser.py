"""The browser the QC tools drive: the installed Chrome, headless, drawing on the GPU, in a profile folder of its own.
(Not Playwright's default profile: its folder's name is what another session's clean-up kills by, and a run would die mid-way.)"""
import os, shutil, tempfile

# Where runs leave their stills, videos and logs: beside the project, not in it. Files written inside it make `next dev` hot-reload, which resets the game's state mid-run.
OUT_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'ride-qc-out'))

ARGS = ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio', '--autoplay-policy=no-user-gesture-required']
HIDE_DEV_BADGE = "document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'nextjs-portal { display: none !important; }'; document.head.append(s); })"


def open_context(p, w, h, touch=False, video_dir=None, dpr=None, args=(), engine='chrome'):
    """A context with one page in it (`ctx.pages[0]`). Close it with close_context."""
    folder = tempfile.mkdtemp(prefix='ride-qc-')
    more = {}
    if video_dir: more.update(record_video_dir=video_dir, record_video_size={'width': w, 'height': h})
    if dpr or touch: more['device_scale_factor'] = dpr or 2
    # (The window's taller than the viewport, or a video's bottom strip is the window's grey.)
    if engine == 'webkit':
        # (Safari's engine, as Playwright builds it: no `is_mobile` on the desktop build.)
        ctx = p.webkit.launch_persistent_context(folder, headless=True, viewport={'width': w, 'height': h}, has_touch=touch, **more)
        # (It has no flag to mute it, and played over the owner's own testing: the game's own mute, then. lib/music.ts MUTE_KEY.)
        ctx.add_init_script("try { localStorage.setItem('ride-muted', '1') } catch {}")
    else:
        ctx = p.chromium.launch_persistent_context(folder, channel='chrome', headless=True, args=ARGS + [f'--window-size={max(w, 500)},{h + 120}'] + list(args),
                                                   viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch, **more)
    ctx.add_init_script(HIDE_DEV_BADGE)
    ctx.qc_folder = folder
    return ctx


def close_context(ctx):
    try: ctx.close()
    finally: shutil.rmtree(ctx.qc_folder, ignore_errors=True)
