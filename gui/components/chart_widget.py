import customtkinter as ctk
import matplotlib
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# 配置中文字体
matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun",
                                           "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False


class ChartWidget(ctk.CTkFrame):
    """Matplotlib图表封装组件"""

    def __init__(self, master, width=5, height=3, dpi=100, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor="#1e1e2e")
        self.ax = self.fig.add_subplot(111)
        self._style_axes()

        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def _style_axes(self):
        self.ax.set_facecolor("#1e1e2e")
        self.ax.tick_params(colors="#888888", labelsize=8)
        self.ax.spines["bottom"].set_color("#333333")
        self.ax.spines["left"].set_color("#333333")
        self.ax.spines["top"].set_visible(False)
        self.ax.spines["right"].set_visible(False)

    def clear(self):
        self.ax.clear()
        self._style_axes()

    def draw(self):
        self.fig.tight_layout()
        self.canvas.draw()

    def plot_line(self, x, y, label=None, color="#4FC3F7"):
        self.ax.plot(x, y, marker="o", markersize=4,
                     color=color, label=label, linewidth=1.5)
        if label:
            self.ax.legend(fontsize=8, facecolor="#1e1e2e",
                           edgecolor="#333333", labelcolor="#cccccc")

    def plot_bar(self, x, y, color="#4FC3F7", width=0.6):
        self.ax.bar(x, y, color=color, width=width, edgecolor="none")

    def plot_pie(self, labels, values, colors=None):
        if not values or sum(values) == 0:
            self.ax.text(0.5, 0.5, "暂无数据", ha="center", va="center",
                         color="#888888", fontsize=10, transform=self.ax.transAxes)
            return
        if colors is None:
            colors = ["#4FC3F7", "#81C784", "#FFB74D", "#E57373", "#BA68C8"]
        wedges, texts, autotexts = self.ax.pie(
            values, labels=labels, colors=colors[:len(values)],
            autopct="%1.0f%%", startangle=90,
            textprops={"color": "#cccccc", "fontsize": 8}
        )
        for t in autotexts:
            t.set_fontsize(7)
            t.set_color("white")
