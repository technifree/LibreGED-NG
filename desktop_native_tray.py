"""Native Linux StatusNotifierItem + DBusMenu, optional on the session bus.
The host renders the menu in its own theme. No Tk or GTK calls on this thread.
"""
import asyncio
import os
import sys
import threading

WATCHER = 'org.kde.StatusNotifierWatcher'
WATCHER_PATH = '/StatusNotifierWatcher'
ITEM_PATH = '/StatusNotifierItem'
MENU_PATH = '/MenuBar'
ITEM_SIGNATURE = '(ia{sv}av)'


def menu_properties(french):
    labels = ('Ouvrir LibreGED', 'Récupération', 'Quitter LibreGED') if french else ('Open LibreGED', 'Recovery', 'Quit LibreGED')
    return {
        0: {'children-display': ('s', 'submenu')},
        1: {'label': ('s', labels[0]), 'enabled': ('b', True), 'visible': ('b', True)},
        2: {'label': ('s', labels[1]), 'enabled': ('b', True), 'visible': ('b', True)},
        3: {'type': ('s', 'separator'), 'visible': ('b', True)},
        4: {'label': ('s', labels[2]), 'enabled': ('b', True), 'visible': ('b', True)},
    }


def dispatch_menu(events, item, event):
    action = {1: 'open', 2: 'recovery', 4: 'quit'}.get(item)
    if event == 'clicked' and action:
        events.put(('tray-action', action))
    return item in (0, 1, 2, 3, 4)


def registered_item(items, unique_name):
    return unique_name in items or unique_name + ITEM_PATH in items


def interfaces(events, image_path, french):
    # Lazy import so source mode without optional desktop modules still works.
    from dbus_next import Variant, DBusError, PropertyAccess
    from dbus_next.service import ServiceInterface, dbus_property, method, signal
    from PIL import Image

    pixmaps = []
    with Image.open(image_path) as source:
        for size in (24, 32, 48, 64):
            rgba = source.convert('RGBA').resize((size, size), Image.Resampling.LANCZOS)
            r, g, b, a = rgba.split()
            # SNI pixels are ARGB32 in network byte order, not RGBA.
            pixmaps.append([size, size, Image.merge('RGBA', (a, r, g, b)).tobytes()])
    properties = menu_properties(french)

    def props(item, names):
        if item not in properties:
            raise DBusError('com.canonical.dbusmenu.Error.InvalidMenuItem', 'Unknown menu item')
        return {key: Variant(*value) for key, value in properties[item].items() if not names or key in names}

    class Item(ServiceInterface):
        def __init__(self):
            super().__init__('org.kde.StatusNotifierItem')

        @dbus_property(access=PropertyAccess.READ)
        def Category(self) -> 's': return 'ApplicationStatus'
        @dbus_property(access=PropertyAccess.READ)
        def Id(self) -> 's': return 'libreged-ng'
        @dbus_property(access=PropertyAccess.READ)
        def Title(self) -> 's': return 'LibreGED NG'
        @dbus_property(access=PropertyAccess.READ)
        def Status(self) -> 's': return 'Active'
        @dbus_property(access=PropertyAccess.READ)
        def WindowId(self) -> 'i': return 0
        @dbus_property(access=PropertyAccess.READ)
        def IconName(self) -> 's': return ''
        @dbus_property(access=PropertyAccess.READ)
        def IconPixmap(self) -> 'a(iiay)': return pixmaps
        @dbus_property(access=PropertyAccess.READ)
        def IconThemePath(self) -> 's': return ''
        @dbus_property(access=PropertyAccess.READ)
        def OverlayIconName(self) -> 's': return ''
        @dbus_property(access=PropertyAccess.READ)
        def OverlayIconPixmap(self) -> 'a(iiay)': return []
        @dbus_property(access=PropertyAccess.READ)
        def AttentionIconName(self) -> 's': return ''
        @dbus_property(access=PropertyAccess.READ)
        def AttentionIconPixmap(self) -> 'a(iiay)': return []
        @dbus_property(access=PropertyAccess.READ)
        def AttentionMovieName(self) -> 's': return ''
        @dbus_property(access=PropertyAccess.READ)
        def ToolTip(self) -> '(sa(iiay)ss)':
            return ['', [], 'LibreGED NG', 'Bibliothèque active' if french else 'Library active']
        @dbus_property(access=PropertyAccess.READ)
        def ItemIsMenu(self) -> 'b': return False
        @dbus_property(access=PropertyAccess.READ)
        def Menu(self) -> 'o': return MENU_PATH
        @signal()
        def NewTitle(self): pass
        @signal()
        def NewIcon(self): pass
        @signal()
        def NewAttentionIcon(self): pass
        @signal()
        def NewOverlayIcon(self): pass
        @signal()
        def NewToolTip(self): pass
        @signal()
        def NewStatus(self, status) -> 's': return status
        @method()
        def Activate(self, x: 'i', y: 'i'):
            # Primary activation: bring the existing application window forward.
            events.put(('tray-action', 'open'))
        @method()
        def SecondaryActivate(self, x: 'i', y: 'i'):
            events.put(('tray-action', 'open'))
        @method()
        def ContextMenu(self, x: 'i', y: 'i'):
            events.put(('tray-action', 'controller'))
        @method()
        def Scroll(self, delta: 'i', orientation: 's'):
            pass

    class Menu(ServiceInterface):
        def __init__(self):
            super().__init__('com.canonical.dbusmenu')
        @dbus_property(access=PropertyAccess.READ)
        def Version(self) -> 'u': return 3
        @dbus_property(access=PropertyAccess.READ)
        def TextDirection(self) -> 's': return 'ltr'
        @dbus_property(access=PropertyAccess.READ)
        def Status(self) -> 's': return 'normal'
        @dbus_property(access=PropertyAccess.READ)
        def IconThemePath(self) -> 'as': return []
        @signal()
        def LayoutUpdated(self, revision, parent) -> 'ui': return [revision, parent]
        @signal()
        def ItemsPropertiesUpdated(self, updated, removed) -> 'a(ia{sv})a(ias)': return [updated, removed]
        @signal()
        def ItemActivationRequested(self, item, timestamp) -> 'iu': return [item, timestamp]
        @method()
        def GetLayout(self, parent_id: 'i', recursion_depth: 'i', property_names: 'as') -> 'u(ia{sv}av)':
            children = []
            if parent_id == 0 and recursion_depth != 0:
                children = [Variant(ITEM_SIGNATURE, [item, props(item, property_names), []]) for item in (1, 2, 3, 4)]
            return [1, [parent_id, props(parent_id, property_names), children]]
        @method()
        def GetGroupProperties(self, ids: 'ai', property_names: 'as') -> 'a(ia{sv})':
            return [[item, props(item, property_names)] for item in (ids or list(properties)) if item in properties]
        @method()
        def GetProperty(self, item: 'i', name: 's') -> 'v':
            data = props(item, [name])
            if name in data:
                return data[name]
            defaults = {'type': ('s', 'standard'), 'label': ('s', ''), 'visible': ('b', True), 'enabled': ('b', True), 'children-display': ('s', ''), 'icon-name': ('s', '')}
            if name in defaults:
                return Variant(*defaults[name])
            raise DBusError('com.canonical.dbusmenu.Error.UnknownProperty', 'Unknown property')
        @method()
        def Event(self, item: 'i', event_id: 's', data: 'v', timestamp: 'u'):
            dispatch_menu(events, item, event_id)
        @method()
        def EventGroup(self, group: 'a(isvu)') -> 'ai':
            return [item for item, event_id, data, timestamp in group if not dispatch_menu(events, item, event_id)]
        @method()
        def AboutToShow(self, item: 'i') -> 'b': return False
        @method()
        def AboutToShowGroup(self, ids: 'ai') -> 'aiai':
            return [[], [item for item in ids if item not in properties]]

    return Item(), Menu()


class NativeTray:
    def __init__(self, events, image_path, french):
        self.events, self.image_path, self.french = events, image_path, french
        self.cancelled = threading.Event()
        self.thread = None

    def start(self):
        if sys.platform != 'linux' or not os.environ.get('DBUS_SESSION_BUS_ADDRESS'):
            return False
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return True

    def stop(self):
        self.cancelled.set()

    def _run(self):
        try:
            asyncio.run(self._session())
        except Exception:
            # Missing dependency, unavailable session bus or noncompliant host:
            # the controller remains available through the preferred tray wrapper.
            pass
        finally:
            self.events.put(('tray-lost', None))

    async def _session(self):
        from dbus_next.aio import MessageBus
        from dbus_next import Message, MessageType
        bus = await asyncio.wait_for(MessageBus().connect(), 2)
        try:
            if self.cancelled.is_set(): return
            # Resolve the current watcher owner, so its replacement is detected.
            reply = await asyncio.wait_for(bus.call(Message(destination='org.freedesktop.DBus', path='/org/freedesktop/DBus', interface='org.freedesktop.DBus', member='GetNameOwner', signature='s', body=[WATCHER])), 2)
            if reply.message_type != MessageType.METHOD_RETURN:
                return
            owner = reply.body[0]
            node = await asyncio.wait_for(bus.introspect(owner, WATCHER_PATH), 2)
            watcher = bus.get_proxy_object(owner, WATCHER_PATH, node).get_interface(WATCHER)
            if not await asyncio.wait_for(watcher.get_is_status_notifier_host_registered(), 2):
                return
            if self.cancelled.is_set(): return
            item, menu = interfaces(self.events, self.image_path, self.french)
            bus.export(ITEM_PATH, item)
            bus.export(MENU_PATH, menu)
            await asyncio.wait_for(watcher.call_register_status_notifier_item(ITEM_PATH), 2)
            # Confirm registration AND presence of a host. Do not equate this
            # with a guaranteed visible icon: --no-tray can always reveal controls.
            async def accepted():
                if not await asyncio.wait_for(watcher.get_is_status_notifier_host_registered(), 1):
                    return False
                items = await asyncio.wait_for(watcher.get_registered_status_notifier_items(), 1)
                return registered_item(items, bus.unique_name)
            for _ in range(5):
                if self.cancelled.is_set(): return
                if await accepted(): break
                await asyncio.sleep(.2)
            else: return
            self.events.put(('tray-ready', None))
            while not self.cancelled.is_set():
                await asyncio.sleep(.5)
                if not await accepted():
                    return
        finally:
            bus.disconnect()
