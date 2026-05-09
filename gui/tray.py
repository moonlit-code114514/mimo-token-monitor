import threading
from PIL import Image, ImageDraw, ImageFont
import pystray
from pystray import MenuItem


class SystemTray:
    """系统托盘管理"""

    def __init__(self, engine, on_show_widget=None, on_hide_widget=None,
                 on_open_main=None, on_sync=None, on_exit=None):
        self.engine = engine
        self._on_show_widget = on_show_widget
        self._on_hide_widget = on_hide_widget
        self._on_open_main = on_open_main
        self._on_sync = on_sync
        self._on_exit = on_exit
        self._icon = None
        self._widget_visible = True
        self._thread = None

    def _create_icon(self) -> Image.Image:
        """生成托盘图标（简单渐变M字母）"""
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        # 背景圆
        draw.ellipse([2, 2, 62, 62], fill=(33, 150, 243, 255))
        # M字母
        try:
            font = ImageFont.truetype("arial.ttf", 36)
        except (IOError, OSError):
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), "M", font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((64 - tw) // 2, (64 - th) // 2 - 2), "M",
                  fill="white", font=font)
        return img

    def _build_menu(self):
        """构建右键菜单"""
        data = self.engine.get_widget_data()
        today_tok = data.get("today_tokens", 0)
        remaining_pct = data.get("remaining_pct", 0)

        items = [
            MenuItem(
                "隐藏小组件" if self._widget_visible else "显示小组件",
                self._toggle_widget,
                default=True
            ),
            MenuItem("立即同步", self._do_sync),
            pystray.Menu.SEPARATOR,
            MenuItem(f"今日: {today_tok:,} tokens", None, enabled=False),
            MenuItem(f"剩余: {remaining_pct:.1f}%", None, enabled=False),
            pystray.Menu.SEPARATOR,
            MenuItem("详细统计", self._open_main),
            MenuItem("退出", self._do_exit),
        ]
        return pystray.Menu(*items)

    def start(self):
        """在后台线程启动托盘"""
        self._icon = pystray.Icon(
            "mimo_monitor",
            self._create_icon(),
            "MiMo Token Monitor",
            self._build_menu()
        )
        self._thread = threading.Thread(target=self._icon.run, daemon=True)
        self._thread.start()

    def stop(self):
        if self._icon:
            self._icon.stop()

    def update(self):
        """更新托盘菜单（数据变化时调用）"""
        if self._icon:
            self._icon.menu = self._build_menu()

    def _toggle_widget(self, icon=None, item=None):
        self._widget_visible = not self._widget_visible
        if self._widget_visible and self._on_show_widget:
            self._on_show_widget()
        elif not self._widget_visible and self._on_hide_widget:
            self._on_hide_widget()
        self.update()

    def _do_sync(self, icon=None, item=None):
        if self._on_sync:
            threading.Thread(target=self._on_sync, daemon=True).start()

    def _open_main(self, icon=None, item=None):
        if self._on_open_main:
            self._on_open_main()

    def _do_exit(self, icon=None, item=None):
        if self._on_exit:
            self._on_exit()
