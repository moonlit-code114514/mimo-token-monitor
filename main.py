"""
MiMo Token Monitor - 桌面悬浮小组件
仿照TouchToken模式的小米MiMo大模型Token用量监控工具
"""
import sys
import os
import logging
import threading
import customtkinter as ctk

# 确保项目根目录在path中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from db.database import Database
from core.engine import Engine
from gui.widget import FloatingWidget
from gui.main_window import MainWindow
from gui.tray import SystemTray

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("data/app.log", encoding="utf-8"),
    ]
)
logger = logging.getLogger(__name__)


class App:
    """主应用程序：协调所有组件"""

    def __init__(self):
        # 创建数据目录
        os.makedirs("data/screenshots", exist_ok=True)

        # 初始化数据库
        self.db = Database("data/mimo_usage.db")

        # 初始化引擎
        self.engine = Engine(self.db)
        self.engine.register_callback(self._on_data_update)

        # GUI主题
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # 隐藏根窗口
        self.root = ctk.CTk()
        self.root.withdraw()
        self.root.title("MiMo Token Monitor")

        # 创建悬浮widget
        self.widget = FloatingWidget(
            self.root,
            engine=self.engine,
            on_sync=self._do_sync,
            on_open_main=self._open_main_window,
        )

        # 创建主窗口（详细统计）
        self.main_window = MainWindow(
            self.root,
            db=self.db,
            engine=self.engine,
        )

        # 创建系统托盘
        self.tray = SystemTray(
            engine=self.engine,
            on_show_widget=self._show_widget,
            on_hide_widget=self._hide_widget,
            on_open_main=self._open_main_window,
            on_sync=self._do_sync,
            on_exit=self._exit,
        )

        # 启动引擎
        self.engine.start()

        # 初始数据加载
        self._refresh_widget()

        # 定时刷新widget
        self._schedule_widget_refresh()

        logger.info("MiMo Token Monitor 启动完成")

    def run(self):
        """启动应用"""
        # 启动托盘
        self.tray.start()

        # 启动主循环
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self._exit()
        finally:
            self.cleanup()

    def _show_widget(self):
        self.root.after(0, self.widget.show)

    def _hide_widget(self):
        self.root.after(0, self.widget.withdraw)

    def _open_main_window(self):
        self.root.after(0, lambda: self.main_window.show())

    def _do_sync(self):
        """手动触发同步"""
        def _sync_thread():
            try:
                result = self.engine.sync_once()
                self.root.after(0, lambda: self._on_data_update(result))
            except Exception as e:
                logger.error(f"同步失败: {e}")
        threading.Thread(target=_sync_thread, daemon=True).start()

    def _on_data_update(self, data: dict):
        """数据更新回调"""
        # 更新widget
        widget_data = self.engine.get_widget_data()
        self.root.after(0, lambda: self.widget.update_data(widget_data))
        # 更新托盘
        self.tray.update()
        # 保存同步时间
        self.db.set_setting("last_sync_time", data.get("timestamp", ""))

    def _refresh_widget(self):
        """刷新widget数据"""
        try:
            data = self.engine.get_widget_data()
            self.widget.update_data(data)
        except Exception as e:
            logger.warning(f"刷新widget失败: {e}")

    def _schedule_widget_refresh(self):
        """每60秒刷新一次widget"""
        self._refresh_widget()
        self.root.after(60000, self._schedule_widget_refresh)

    def _exit(self):
        """退出应用"""
        logger.info("正在退出...")
        self.root.after(0, self._do_exit)

    def _do_exit(self):
        self.cleanup()
        self.root.quit()
        sys.exit(0)

    def cleanup(self):
        """清理资源"""
        try:
            self.tray.stop()
        except Exception:
            pass
        try:
            self.engine.cleanup()
        except Exception:
            pass
        try:
            self.db.close()
        except Exception:
            pass
        logger.info("清理完成")


def main():
    # 确保已安装依赖
    try:
        import customtkinter
        import pystray
        from PIL import Image
    except ImportError as e:
        print(f"缺少依赖: {e}")
        print("请运行: pip install -r requirements.txt")
        sys.exit(1)

    app = App()
    app.run()


if __name__ == "__main__":
    main()
