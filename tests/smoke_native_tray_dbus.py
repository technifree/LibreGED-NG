"""Exercise the actual D-Bus adapter against a minimal watcher on a PRIVATE bus.
Run: dbus-run-session -- python tests/smoke_native_tray_dbus.py
No real desktop panel or existing application is modified.
"""
import asyncio
import queue
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dbus_next import MessageType, PropertyAccess, Variant
from dbus_next.aio import MessageBus
from dbus_next.service import ServiceInterface, dbus_property, method
from desktop_native_tray import NativeTray, WATCHER, WATCHER_PATH, ITEM_PATH, MENU_PATH


class Watcher(ServiceInterface):
    def __init__(self):
        super().__init__(WATCHER)
        self.host = True
        self.items = []

    @dbus_property(access=PropertyAccess.READ)
    def IsStatusNotifierHostRegistered(self) -> 'b': return self.host

    @dbus_property(access=PropertyAccess.READ)
    def RegisteredStatusNotifierItems(self) -> 'as': return self.items

    @method()
    def RegisterStatusNotifierItem(self, item: 's'): pass

    def capture(self, message):
        if (message.message_type == MessageType.METHOD_CALL and message.path == WATCHER_PATH
                and message.interface == WATCHER and message.member == 'RegisterStatusNotifierItem'):
            self.items.append(message.sender + message.body[0])
        return None  # normal ServiceInterface handles the reply


async def main():
    bus = await MessageBus().connect()
    watcher = Watcher()
    bus.export(WATCHER_PATH, watcher)
    bus.add_message_handler(watcher.capture)
    await bus.request_name(WATCHER)
    events = queue.Queue()
    tray = NativeTray(events, ROOT/'web/assets/pwa-192.png', True)
    try:
        assert tray.start()
        assert await asyncio.to_thread(events.get, True, 12) == ('tray-ready', None)
        sender = watcher.items[0].removesuffix(ITEM_PATH)
        item_node = await bus.introspect(sender, ITEM_PATH)
        item = bus.get_proxy_object(sender, ITEM_PATH, item_node).get_interface('org.kde.StatusNotifierItem')
        assert await item.get_menu() == MENU_PATH
        assert await item.get_item_is_menu() is False
        await item.call_activate(0, 0)
        assert await asyncio.to_thread(events.get, True, 2) == ('tray-action', 'open')
        pixmaps = await item.get_icon_pixmap()
        assert all(len(pixels) == width*height*4 for width, height, pixels in pixmaps)
        assert len(pixmaps) == 4
        menu_node = await bus.introspect(sender, MENU_PATH)
        menu = bus.get_proxy_object(sender, MENU_PATH, menu_node).get_interface('com.canonical.dbusmenu')
        revision, layout = await menu.call_get_layout(0, -1, [])
        assert revision == 1 and layout[0] == 0
        children = [v.value for v in layout[2]]
        assert [node[0] for node in children] == [1,2,3,4]
        assert children[0][1]['label'].value == 'Ouvrir LibreGED'
        assert children[2][1]['type'].value == 'separator'
        assert children[3][1]['label'].value == 'Quitter LibreGED'
        for item_id, action in ((1,'open'), (2,'recovery'), (4,'quit')):
            await menu.call_event(item_id, 'clicked', Variant('s',''), 0)
            assert await asyncio.to_thread(events.get, True, 2) == ('tray-action', action)
        watcher.host = False
        assert await asyncio.to_thread(events.get, True, 4) == ('tray-lost', None)
        print('PASS: native D-Bus registration, icon, DBusMenu layout, three actions, host disappearance')
    finally:
        tray.stop()
        if tray.thread: await asyncio.to_thread(tray.thread.join, 4)
        bus.disconnect()


if __name__ == '__main__': asyncio.run(main())
