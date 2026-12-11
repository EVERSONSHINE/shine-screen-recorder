from dataclasses import dataclass


@dataclass(frozen=True)
class CaptureRect:
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self):
        if self.width < 2 or self.height < 2:
            raise ValueError("A área deve ter pelo menos 2 × 2 pixels.")

    def map_selection(self, x, y, width, height, logical_width, logical_height):
        left = round(x * self.width / logical_width)
        top = round(y * self.height / logical_height)
        right = round((x + width) * self.width / logical_width)
        bottom = round((y + height) * self.height / logical_height)
        return CaptureRect(self.x + left, self.y + top, right - left, bottom - top)
