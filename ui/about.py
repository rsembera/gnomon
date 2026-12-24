"""What Gnomon says about itself: the first-launch hint and the About box.

Gnomon has no Dock icon and no menu bar, by design. For the person who
built it that is the point; for someone who has just downloaded it, it is a
small clock that offers no way to configure or quit it. The hint, shown
once, is the whole of the instruction manual: drag it, right-click it.
"""

from __future__ import annotations

from AppKit import NSAlert

from core import __version__
from ui.alert_form import run_in_front

APP_NAME = "Gnomon"
COPYRIGHT = "Copyright \u00a9 2026 Richard Sembera"
CREDITS = (
    "A small always-on-top clock for timing sessions.\n\n"
    "Free software under the GNU Affero General Public License v3. "
    "It connects to nothing and collects nothing."
)

# Gnomon makes no network connections, so it cannot say whether it is out of
# date. The page can: it compares the version after the # with the latest
# release. That part of an address stays in the browser and is not sent to
# the website.
UPDATE_PAGE = "https://richardsembera.ncf.ca/gnomon.html"


def update_url() -> str:
    return f"{UPDATE_PAGE}#have={__version__}"


WELCOME_TITLE = "Gnomon is the small clock at the top of your screen"
WELCOME_TEXT = (
    "Drag it wherever you like.\n\n"
    "Right-click it (or click with two fingers) for everything else: colours, "
    "fonts, size, a session alert, and Quit.\n\n"
    "There is no Dock icon and no menu bar. The clock is the whole app."
)
WELCOME_BUTTON = "Got It"


def show_welcome(near=None) -> None:
    """The first-launch hint. Blocks until dismissed. (`near`: see run_in_front.)"""
    alert = NSAlert.alloc().init()
    alert.setMessageText_(WELCOME_TITLE)
    alert.setInformativeText_(WELCOME_TEXT)
    alert.addButtonWithTitle_(WELCOME_BUTTON)
    run_in_front(alert, near=near)


def build_about():
    """The About box: version, licence, copyright.

    An alert like the others, not the standard About panel. The panel opens
    as an ordinary window, which a full-screen call hides, and closing it
    leaves Gnomon as the active app with keyboard focus nowhere.
    """
    alert = NSAlert.alloc().init()
    alert.setMessageText_(f"{APP_NAME} {__version__}")
    alert.setInformativeText_(f"{CREDITS}\n\n{COPYRIGHT}")
    alert.addButtonWithTitle_("OK")
    return alert


def show_about(near=None) -> None:
    """Blocks until dismissed, then hands focus back."""
    run_in_front(build_about(), near=near)
