from __future__ import annotations

from collections.abc import Callable

import numpy as np
import PIL.Image
import PIL.ImageEnhance
from PyQt5 import QtWidgets
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage

_SPATIAL_VALUE_RANGE = 50  # fixed value_range used by the spatial checkbox


def _spatial_contrast(img_pil: PIL.Image.Image) -> PIL.Image.Image:
    """Center-based spatial contrast normalisation.

    For each channel, samples the mean of the central 1/5 × 1/5 region and
    maps [mean - value_range, mean + value_range] to [0, 255].
    """
    img = np.array(img_pil)  # RGB, shape (H, W, 3)
    h, w = img.shape[:2]
    cx, cy = w // 2, h // 2
    result = img.copy().astype(np.float32)
    for ch in range(3):
        channel = img[:, :, ch].astype(np.float32)
        mean = channel[cy - h // 10: cy + h // 10, cx - w // 10: cx + w // 10].mean()
        pixel_min = mean - _SPATIAL_VALUE_RANGE
        channel = channel - pixel_min
        channel /= _SPATIAL_VALUE_RANGE * 2
        result[:, :, ch] = (channel * 255).clip(0, 255)
    return PIL.Image.fromarray(result.astype(np.uint8))


def _extract_channel(img_pil: PIL.Image.Image, ch: int) -> PIL.Image.Image:
    """Return a grayscale-RGB image showing a single channel (0=R, 1=G, 2=B)."""
    arr = np.array(img_pil)
    channel = arr[:, :, ch]
    mono = np.stack([channel, channel, channel], axis=2)
    return PIL.Image.fromarray(mono)


class BrightnessContrastDialog(QtWidgets.QDialog):
    _base_value = 50

    img: PIL.Image.Image

    def __init__(
        self,
        img: PIL.Image.Image,
        callback: Callable[[QImage], None],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Adjustments"))
        self.setModal(True)

        self._on_image_changed = callback

        sliders = {}
        layouts = {}
        for title in ["Brightness:", "Contrast:"]:
            layout = QtWidgets.QHBoxLayout()
            title_label = QtWidgets.QLabel(self.tr(title))
            title_label.setFixedWidth(75)
            layout.addWidget(title_label)
            #
            slider = QtWidgets.QSlider(Qt.Horizontal)
            slider.setRange(0, 3 * self._base_value)
            slider.setValue(self._base_value)
            layout.addWidget(slider)
            #
            value_label = QtWidgets.QLabel(f"{slider.value() / self._base_value:.2f}")
            value_label.setAlignment(Qt.AlignRight)
            layout.addWidget(value_label)
            #
            slider.valueChanged.connect(lambda _: self.apply())
            slider.valueChanged.connect(
                lambda _,
                value_label_=value_label,
                slider_=slider: value_label_.setText(
                    f"{slider_.value() / self._base_value:.2f}"
                )
            )
            layouts[title] = layout
            sliders[title] = slider

        self.slider_brightness = sliders["Brightness:"]
        self.slider_contrast = sliders["Contrast:"]
        del sliders

        grayscale_layout = QtWidgets.QHBoxLayout()
        grayscale_title = QtWidgets.QLabel(self.tr("Grayscale:"))
        grayscale_title.setFixedWidth(75)
        grayscale_layout.addWidget(grayscale_title)
        #
        self.slider_grayscale = QtWidgets.QSlider(Qt.Horizontal)
        self.slider_grayscale.setRange(0, self._base_value)
        self.slider_grayscale.setValue(0)
        grayscale_layout.addWidget(self.slider_grayscale)
        #
        grayscale_value_label = QtWidgets.QLabel(
            f"{self.slider_grayscale.value() / self._base_value:.2f}"
        )
        grayscale_value_label.setAlignment(Qt.AlignRight)
        grayscale_layout.addWidget(grayscale_value_label)
        #
        self.slider_grayscale.valueChanged.connect(lambda _: self.apply())
        self.slider_grayscale.valueChanged.connect(
            lambda _: grayscale_value_label.setText(
                f"{self.slider_grayscale.value() / self._base_value:.2f}"
            )
        )

        sharpness_layout = QtWidgets.QHBoxLayout()
        sharpness_title = QtWidgets.QLabel(self.tr("Sharpness:"))
        sharpness_title.setFixedWidth(75)
        sharpness_layout.addWidget(sharpness_title)
        #
        self.slider_sharpness = QtWidgets.QSlider(Qt.Horizontal)
        self.slider_sharpness.setRange(0, 3 * self._base_value)
        self.slider_sharpness.setValue(self._base_value)
        sharpness_layout.addWidget(self.slider_sharpness)
        #
        sharpness_value_label = QtWidgets.QLabel(
            f"{self.slider_sharpness.value() / self._base_value:.2f}"
        )
        sharpness_value_label.setAlignment(Qt.AlignRight)
        sharpness_layout.addWidget(sharpness_value_label)
        #
        self.slider_sharpness.valueChanged.connect(lambda _: self.apply())
        self.slider_sharpness.valueChanged.connect(
            lambda _: sharpness_value_label.setText(
                f"{self.slider_sharpness.value() / self._base_value:.2f}"
            )
        )

        # Spatial checkbox
        spatial_layout = QtWidgets.QHBoxLayout()
        spatial_title = QtWidgets.QLabel(self.tr("Spatial:"))
        spatial_title.setFixedWidth(75)
        spatial_layout.addWidget(spatial_title)
        self.checkbox_spatial = QtWidgets.QCheckBox()
        spatial_layout.addWidget(self.checkbox_spatial)
        spatial_layout.addStretch()
        self.checkbox_spatial.stateChanged.connect(lambda _: self.apply())

        # R / G / B channel checkboxes (mutually exclusive)
        channel_layout = QtWidgets.QHBoxLayout()
        channel_title = QtWidgets.QLabel(self.tr("Channel:"))
        channel_title.setFixedWidth(75)
        channel_layout.addWidget(channel_title)
        self.checkbox_channel_r = QtWidgets.QCheckBox("R")
        self.checkbox_channel_g = QtWidgets.QCheckBox("G")
        self.checkbox_channel_b = QtWidgets.QCheckBox("B")
        channel_layout.addWidget(self.checkbox_channel_r)
        channel_layout.addWidget(self.checkbox_channel_g)
        channel_layout.addWidget(self.checkbox_channel_b)
        channel_layout.addStretch()

        def _make_exclusive(checked_box, others):
            def handler(state):
                if state == Qt.Checked:
                    for box in others:
                        box.blockSignals(True)
                        box.setChecked(False)
                        box.blockSignals(False)
                self.apply()
            return handler

        self.checkbox_channel_r.stateChanged.connect(
            _make_exclusive(self.checkbox_channel_r,
                            [self.checkbox_channel_g, self.checkbox_channel_b])
        )
        self.checkbox_channel_g.stateChanged.connect(
            _make_exclusive(self.checkbox_channel_g,
                            [self.checkbox_channel_r, self.checkbox_channel_b])
        )
        self.checkbox_channel_b.stateChanged.connect(
            _make_exclusive(self.checkbox_channel_b,
                            [self.checkbox_channel_r, self.checkbox_channel_g])
        )

        reset_button = QtWidgets.QPushButton(self.tr("Reset"))
        reset_button.clicked.connect(self._reset)

        v_layout = QtWidgets.QVBoxLayout()
        v_layout.addLayout(layouts["Brightness:"])
        v_layout.addLayout(layouts["Contrast:"])
        v_layout.addLayout(grayscale_layout)
        v_layout.addLayout(sharpness_layout)
        v_layout.addLayout(spatial_layout)
        v_layout.addLayout(channel_layout)
        v_layout.addWidget(reset_button)
        del layouts
        self.setLayout(v_layout)

        self._alpha = None
        if "A" in img.getbands():
            self._alpha = img.getchannel("A")
        if img.mode != "RGB":
            img = img.convert("RGB")
        self.img = img

    def _reset(self) -> None:
        self.slider_brightness.setValue(self._base_value)
        self.slider_contrast.setValue(self._base_value)
        self.slider_grayscale.setValue(0)
        self.slider_sharpness.setValue(self._base_value)
        self.checkbox_spatial.setChecked(False)
        self.checkbox_channel_r.setChecked(False)
        self.checkbox_channel_g.setChecked(False)
        self.checkbox_channel_b.setChecked(False)

    def apply(self) -> None:
        img: PIL.Image.Image = self.img
        enhancers = [
            (
                self.slider_brightness.value() / self._base_value,
                PIL.ImageEnhance.Brightness,
            ),
            (
                self.slider_contrast.value() / self._base_value,
                PIL.ImageEnhance.Contrast,
            ),
            (
                self.slider_sharpness.value() / self._base_value,
                PIL.ImageEnhance.Sharpness,
            ),
        ]
        for factor, enhancer_cls in enhancers:
            if factor == 1.0:
                continue
            img = enhancer_cls(img).enhance(factor)

        if self.checkbox_spatial.isChecked():
            img = _spatial_contrast(img)

        grayscale_factor = self.slider_grayscale.value() / self._base_value
        if grayscale_factor > 0:
            img = PIL.ImageEnhance.Color(img).enhance(1.0 - grayscale_factor)

        if self.checkbox_channel_r.isChecked():
            img = _extract_channel(img, 0)
        elif self.checkbox_channel_g.isChecked():
            img = _extract_channel(img, 1)
        elif self.checkbox_channel_b.isChecked():
            img = _extract_channel(img, 2)

        fmt: QImage.Format
        if self._alpha is None:
            fmt = QImage.Format_RGB888
        else:
            img = img.convert("RGBA")
            img.putalpha(self._alpha)
            fmt = QImage.Format_RGBA8888

        qimage = QImage(
            img.tobytes(), img.width, img.height, img.width * len(img.getbands()), fmt
        )
        self._on_image_changed(qimage)
