# Импорт стандартных библиотек
import os               # для работы с файловой системой (пути, существование файлов)
import glob             # для поиска файлов по шаблону (например, picture1.*)
import tkinter as tk    # основная GUI-библиотека
from tkinter import ttk, filedialog, messagebox  # компоненты Tkinter: виджеты, диалоги, сообщения
from PIL import Image, ImageTk  # работа с изображениями (Pillow)
import math             # для математических функций (exp, sqrt и т.д.)

# Заголовок окна приложения
APP_TITLE = "Filters: Grey, Blur, Contrast, Brightness, Invert - R3313"

# --------- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---------

def pil_to_tk(img, max_w, max_h):
    """
    Преобразует PIL-изображение в формат, подходящий для отображения в Tkinter.
    Масштабирует изображение под заданные максимальные размеры с сохранением пропорций.
    """
    if img is None:  # если изображение не задано — ничего не возвращаем
        return None
    w, h = img.size  # получаем исходные размеры
    if w == 0 or h == 0:  # защита от деления на ноль
        return None
    # Вычисляем коэффициент масштабирования, чтобы изображение поместилось в заданные рамки
    scale = min(max_w / w, max_h / h)
    scale = max(scale, 1e-6)  # избегаем нулевого масштаба
    # Масштабируем с использованием высококачественного алгоритма LANCZOS
    thumb = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
    # Преобразуем в PhotoImage — единственный формат, который понимает Tkinter
    return ImageTk.PhotoImage(thumb)

def ensure_rgb(img):
    """
    Гарантирует, что изображение в режиме RGB.
    Некоторые форматы (например, RGBA, L, P) нужно конвертировать.
    """
    if img is None:
        return None
    if img.mode != "RGB":
        return img.convert("RGB")  # конвертируем в RGB
    return img  # уже RGB — возвращаем как есть

def find_builtin_picture(base_name: str) -> str | None:
    """
    Ищет встроенные изображения (picture1, picture2) в текущей папке или в подпапке assets.
    Поддерживает разные расширения.
    """
    exts = ["png", "jpg", "jpeg", "bmp", "webp", "tif", "tiff"]  # поддерживаемые форматы
    here = os.path.dirname(os.path.abspath(__file__))  # путь к папке со скриптом

    # Сначала ищем напрямую в папке скрипта
    for ext in exts:
        cand = os.path.join(here, f"{base_name}.{ext}")
        if os.path.isfile(cand):
            return cand

    # Затем — в подпапке assets
    assets = os.path.join(here, "assets")
    for ext in exts:
        cand = os.path.join(assets, f"{base_name}.{ext}")
        if os.path.isfile(cand):
            return cand

    # Если не нашли по точным именам — ищем любые файлы с таким базовым именем
    matches = glob.glob(os.path.join(here, f"{base_name}.*")) + glob.glob(os.path.join(assets, f"{base_name}.*"))
    for m in matches:
        if os.path.isfile(m):
            return m

    return None  # ничего не найдено

# --------- РЕАЛИЗАЦИЯ ФИЛЬТРОВ ВРУЧНУЮ (БЕЗ ГОТОВЫХ ФУНКЦИЙ PIL) ---------

def apply_grey_manual(img):
    """
    Преобразует изображение в оттенки серого по формуле восприятия яркости человеком:
    Y = 0.299*R + 0.587*G + 0.114*B
    Это стандартная формула из ITU-R BT.601.
    """
    img = ensure_rgb(img)  # гарантируем RGB
    w, h = img.size
    new_img = Image.new("RGB", (w, h))  # создаём новое чёрно-белое изображение
    pixels = img.load()        # ускоренный доступ к пикселям исходника
    new_pixels = new_img.load()  # ускоренный доступ к пикселям результата

    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y]  # получаем RGB компоненты
            # Вычисляем яркость по взвешенной формуле
            gray = int(0.299 * r + 0.587 * g + 0.114 * b)
            # Записываем одинаковое значение во все три канала → серый цвет
            new_pixels[x, y] = (gray, gray, gray)
    return new_img

def apply_invert_manual(img):
    """
    Инвертирует цвета: каждый канал заменяется на (255 - значение).
    Чёрный → белый, красный → бирюзовый и т.д.
    """
    img = ensure_rgb(img)
    w, h = img.size
    new_img = Image.new("RGB", (w, h))
    pixels = img.load()
    new_pixels = new_img.load()

    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y]
            # Инверсия: 255 - значение канала
            new_pixels[x, y] = (255 - r, 255 - g, 255 - b)
    return new_img

def create_gaussian_kernel(radius):
    """
    Создаёт одномерное ядро Гаусса для размытия.
    Используется разделимая свёртка: сначала по горизонтали, потом по вертикали.
    sigma ≈ radius / 3 — эмпирическое правило для связи радиуса и стандартного отклонения.
    """
    if radius <= 0:
        return [1.0]  # без размытия

    sigma = radius / 3.0  # стандартное отклонение
    size = int(2 * math.ceil(radius) + 1)  # размер ядра: нечётный, покрывает ±radius
    kernel = []
    center = size // 2  # центр ядра
    total = 0.0

    # Заполняем ядро значениями функции Гаусса
    for i in range(size):
        x = i - center  # расстояние от центра
        val = math.exp(-(x * x) / (2 * sigma * sigma))  # формула Гаусса
        kernel.append(val)
        total += val

    # Нормализуем ядро: сумма = 1 → яркость не меняется
    kernel = [v / total for v in kernel]
    return kernel

def apply_blur_manual(img, radius):
    """
    Применяет размытие по Гауссу с заданным радиусом.
    Использует разделимую свёртку для ускорения: O(n) вместо O(n²).
    """
    if radius <= 0:
        return img.copy()  # без изменений

    img = ensure_rgb(img)
    w, h = img.size
    pixels = img.load()

    # Получаем ядро Гаусса
    kernel = create_gaussian_kernel(radius)
    k_size = len(kernel)
    k_half = k_size // 2  # половина размера ядра (для границ)

    # Промежуточное изображение после горизонтального прохода
    temp_img = Image.new("RGB", (w, h))
    temp_pixels = temp_img.load()

    # Горизонтальная свёртка
    for y in range(h):
        for x in range(w):
            r_sum = g_sum = b_sum = 0.0
            for i, weight in enumerate(kernel):
                # Берём пиксель с учётом смещения; у границ — зеркальное отражение (clamp)
                src_x = min(max(x + i - k_half, 0), w - 1)
                r, g, b = pixels[src_x, y]
                r_sum += r * weight
                g_sum += g * weight
                b_sum += b * weight
            # Записываем результат горизонтального размытия
            temp_pixels[x, y] = (int(r_sum), int(g_sum), int(b_sum))

    # Финальное изображение после вертикального прохода
    final_img = Image.new("RGB", (w, h))
    final_pixels = final_img.load()

    # Вертикальная свёртка
    for x in range(w):
        for y in range(h):
            r_sum = g_sum = b_sum = 0.0
            for i, weight in enumerate(kernel):
                src_y = min(max(y + i - k_half, 0), h - 1)
                r, g, b = temp_pixels[x, src_y]
                r_sum += r * weight
                g_sum += g * weight
                b_sum += b * weight
            final_pixels[x, y] = (int(r_sum), int(g_sum), int(b_sum))

    return final_img

def apply_contrast_manual(img, factor):
    """
    Изменяет контраст изображения.
    Формула: new_pixel = factor * (old_pixel - 128) + 128
    При factor=1 — без изменений.
    При factor>1 — контраст усиливается (яркие ярче, тёмные темнее).
    При factor<1 — контраст уменьшается (всё стремится к серому).
    """
    img = ensure_rgb(img)
    w, h = img.size
    new_img = Image.new("RGB", (w, h))
    pixels = img.load()
    new_pixels = new_img.load()

    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y]
            # Применяем формулу контраста к каждому каналу
            r = int(factor * (r - 128) + 128)
            g = int(factor * (g - 128) + 128)
            b = int(factor * (b - 128) + 128)
            # Ограничиваем значения в диапазоне [0, 255]
            r = max(0, min(255, r))
            g = max(0, min(255, g))
            b = max(0, min(255, b))
            new_pixels[x, y] = (r, g, b)
    return new_img

def apply_brightness_manual(img, factor):
    """
    Изменяет яркость изображения.
    Формула: new_pixel = old_pixel * factor
    При factor=1 — без изменений.
    При factor>1 — изображение светлее.
    При factor<1 — темнее.
    """
    img = ensure_rgb(img)
    w, h = img.size
    new_img = Image.new("RGB", (w, h))
    pixels = img.load()
    new_pixels = new_img.load()

    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y]
            # Умножаем каждый канал на коэффициент яркости
            r = int(r * factor)
            g = int(g * factor)
            b = int(b * factor)
            # Ограничиваем значения
            r = max(0, min(255, r))
            g = max(0, min(255, g))
            b = max(0, min(255, b))
            new_pixels[x, y] = (r, g, b)
    return new_img

# --------- КЛАСС ПРИЛОЖЕНИЯ ---------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1100x760")      # начальный размер окна
        self.minsize(900, 600)         # минимальный размер

        # Хранение изображений
        self.src_img = None            # исходное изображение
        self.result_img = None         # текущий результат обработки

        # Для "живого" режима (ползунки)
        self.active_tool = None        # какой фильтр сейчас активен ('blur', 'contrast' и т.д.)
        self.live_base = None          # базовое изображение для живого режима (до изменений)

        self._build_ui()               # строим интерфейс
        # При изменении размера окна перерисовываем изображения
        self.bind("<Configure>", lambda e: self._refresh())

    def _build_ui(self):
        """Создаёт весь пользовательский интерфейс."""
        # Верхняя панель с кнопками и ползунками
        top = ttk.Frame(self, padding=8)
        top.pack(side=tk.TOP, fill=tk.X)

        # Кнопка "Grey"
        ttk.Button(top, text="Grey", command=self.apply_grey).grid(row=0, column=0, padx=6)
        # Кнопка "Blur" — активирует живой режим размытия
        ttk.Button(top, text="Blur", command=lambda: self._activate_live('blur')).grid(row=0, column=1, padx=(0,6))

        # Подпись и ползунок для радиуса размытия
        ttk.Label(top, text="Radius:").grid(row=0, column=2, padx=(12,4), sticky="e")
        self.radius = tk.DoubleVar(value=2.0)  # переменная Tkinter для хранения значения
        ttk.Scale(top, from_=0.0, to=25.0, variable=self.radius,
                  command=lambda *_: self._apply_live(),  # при движении ползунка — применяем фильтр
                  orient="horizontal").grid(row=0, column=3, sticky="we", padx=(0,8))
        self._value_label(top, self.radius, 4)  # метка с числовым значением

        # Вертикальный разделитель
        ttk.Separator(top, orient="vertical").grid(row=0, column=5, sticky="ns", padx=8)

        # Контраст
        ttk.Button(top, text="Contrast", command=lambda: self._activate_live('contrast')).grid(row=0, column=6, padx=(0,6))
        ttk.Label(top, text="Factor:").grid(row=0, column=7, padx=(6,4), sticky="e")
        self.contrast = tk.DoubleVar(value=1.0)
        ttk.Scale(top, from_=0.0, to=3.0, variable=self.contrast,
                  command=lambda *_: self._apply_live(),
                  orient="horizontal").grid(row=0, column=8, sticky="we", padx=(0,8))
        self._value_label(top, self.contrast, 9)

        ttk.Separator(top, orient="vertical").grid(row=0, column=10, sticky="ns", padx=8)

        # Яркость
        ttk.Label(top, text="Brightness").grid(row=0, column=11, padx=(0,4), sticky="w")
        ttk.Button(top, text="Bright", command=lambda: self._activate_live('brightness')).grid(row=0, column=12, padx=(4,6))
        self.brightness = tk.DoubleVar(value=1.0)
        ttk.Scale(top, from_=0.0, to=3.0, variable=self.brightness,
                  command=lambda *_: self._apply_live(),
                  orient="horizontal").grid(row=0, column=13, sticky="we", padx=(0,8))
        self._value_label(top, self.brightness, 14)

        ttk.Separator(top, orient="vertical").grid(row=0, column=15, sticky="ns", padx=8)

        # Остальные кнопки
        ttk.Button(top, text="Invert Colors", command=self.apply_invert).grid(row=0, column=16, padx=(0,8))
        ttk.Button(top, text="Save PNG", command=self.save_png).grid(row=0, column=17, padx=(0,8))
        ttk.Button(top, text="Open...", command=self.open_dialog).grid(row=0, column=18, padx=(0,8))
        ttk.Button(top, text="Reset", command=self.reset_result).grid(row=0, column=19, padx=(0,8))

        # Растягиваем ползунки по ширине
        for col in (3, 8, 13):
            top.columnconfigure(col, weight=1)

        # Центральная область с двумя холстами
        mid = ttk.Frame(self, padding=8)
        mid.pack(fill=tk.BOTH, expand=True)

        # Левая часть — исходное изображение
        left = ttk.Frame(mid)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0,4))
        self.canvas_src = tk.Canvas(left, bg="#e9e9e9", highlightthickness=0)
        self.canvas_src.pack(fill=tk.BOTH, expand=True)
        ttk.Label(left, text="Исходное").pack(fill=tk.X, pady=(6,0))

        # Правая часть — результат
        right = ttk.Frame(mid)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4,0))
        self.canvas_res = tk.Canvas(right, bg="#1a1a1a", highlightthickness=0)
        self.canvas_res.pack(fill=tk.BOTH, expand=True)
        ttk.Label(right, text="Результат").pack(fill=tk.X, pady=(6,0))

        # Нижняя панель — кнопки для встроенных изображений
        bottom = ttk.Frame(self, padding=(8,0,8,8))
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Button(bottom, text="Picture 1", command=lambda: self.load_builtin("picture1")).pack(side=tk.LEFT, padx=(0,6))
        ttk.Button(bottom, text="Picture 2", command=lambda: self.load_builtin("picture2")).pack(side=tk.LEFT, padx=(0,6))

    def _value_label(self, parent, var, col):
        """
        Создаёт метку, которая автоматически обновляется при изменении переменной Tkinter.
        Показывает текущее значение ползунка с точностью до 1 знака после запятой.
        """
        lbl = ttk.Label(parent, width=4, anchor="e")
        lbl.grid(row=0, column=col, sticky="e")
        # Связываем изменение переменной с обновлением текста метки
        var.trace_add("write", lambda *_: lbl.config(text=f"{var.get():.1f}"))
        lbl.config(text=f"{var.get():.1f}")  # начальное значение

    # ---------- РАБОТА С ФАЙЛАМИ ----------

    def open_dialog(self):
        """Открывает диалог выбора файла и загружает изображение."""
        path = filedialog.askopenfilename(
            title="Открыть изображение",
            filetypes=[("Images","*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff"), ("All files","*.*")],
            initialdir="."
        )
        if path:
            self.load_image(path)

    def load_builtin(self, base_name: str):
        """Загружает встроенное изображение (picture1 или picture2)."""
        path = find_builtin_picture(base_name)
        if not path:
            messagebox.showwarning(
                "Файл не найден",
                f"Не нашёл {base_name} с расширением png/jpg/jpeg/bmp/webp/tif/tiff.\n"
                f"Положите файл рядом со скриптом или в папку ./assets, например:\n"
                f"{base_name}.png"
            )
            return
        self.load_image(path)

    def load_image(self, path):
        """Загружает изображение из файла и сбрасывает состояние."""
        try:
            img = Image.open(path).convert("RGB")  # сразу в RGB
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть файл:\n{e}")
            return
        self.src_img = img
        self.result_img = img.copy()  # копия для обработки
        self._exit_live()  # выходим из живого режима
        self._refresh()    # перерисовываем

    def save_png(self):
        """Сохраняет результат в PNG-файл."""
        if self.result_img is None:
            messagebox.showinfo("Сохранение", "Нет результата для сохранения.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            filetypes=[("PNG","*.png")],
                                            title="Сохранить результат как PNG")
        if not path:
            return
        try:
            self.result_img.save(path, "PNG")
            messagebox.showinfo("Готово", f"Сохранено:\n{path}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить:\n{e}")

    # ---------- ФИЛЬТРЫ (МОМЕНТАЛЬНЫЕ) ----------

    def reset_result(self):
        """Сбрасывает результат к исходному изображению."""
        if self.src_img is None:
            return
        self.result_img = self.src_img.copy()
        self._exit_live()
        self._refresh()

    def apply_grey(self):
        """Применяет фильтр серого (вручную)."""
        if self.result_img is None:
            return
        self._exit_live()  # выключаем живой режим
        self.result_img = apply_grey_manual(self.result_img)
        self._refresh()

    def apply_invert(self):
        """Применяет инверсию цветов (вручную)."""
        if self.result_img is None:
            return
        self._exit_live()
        self.result_img = apply_invert_manual(self.result_img)
        self._refresh()

    # ---------- ЖИВЫЕ РЕЖИМЫ ----------

    def _activate_live(self, tool):
        """
        Активирует "живой" режим для заданного инструмента.
        Сохраняет текущее состояние как базу для изменений.
        """
        if self.result_img is None:
            return
        self.active_tool = tool
        self.live_base = self.result_img.copy()  # сохраняем основу
        self._apply_live()  # сразу применяем текущее значение ползунка

    def _exit_live(self):
        """Выходит из живого режима."""
        self.active_tool = None
        self.live_base = None

    def _apply_live(self):
        """Применяет текущий живой фильтр к базовому изображению."""
        if self.live_base is None or self.active_tool is None:
            return
        img = self.live_base.copy()
        # В зависимости от активного инструмента — применяем нужный фильтр
        if self.active_tool == 'blur':
            img = apply_blur_manual(img, float(self.radius.get()))
        elif self.active_tool == 'contrast':
            img = apply_contrast_manual(img, float(self.contrast.get()))
        elif self.active_tool == 'brightness':
            img = apply_brightness_manual(img, float(self.brightness.get()))
        self.result_img = img
        self._refresh()

    # ---------- ОТРИСОВКА ИЗОБРАЖЕНИЙ ----------

    def _refresh(self):
        """Перерисовывает оба холста с учётом текущих изображений и размеров окна."""
        # Очищаем оба холста
        for cv in (self.canvas_src, self.canvas_res):
            cv.delete("all")

        # Рисуем исходное изображение
        if self.src_img:
            tkimg = pil_to_tk(self.src_img, self.canvas_src.winfo_width(), self.canvas_src.winfo_height())
            self.canvas_src.image = tkimg  # сохраняем ссылку (иначе сборщик мусора удалит)
            self.canvas_src.create_image(self.canvas_src.winfo_width()//2, self.canvas_src.winfo_height()//2,
                                         image=tkimg, anchor="center")

        # Рисуем результат
        if self.result_img:
            tkimg = pil_to_tk(self.result_img, self.canvas_res.winfo_width(), self.canvas_res.winfo_height())
            self.canvas_res.image = tkimg
            self.canvas_res.create_image(self.canvas_res.winfo_width()//2, self.canvas_res.winfo_height()//2,
                                         image=tkimg, anchor="center")

# ---------- ЗАПУСК ПРИЛОЖЕНИЯ ----------

if __name__ == "__main__":
    App().mainloop()  # запускаем основной цикл GUI