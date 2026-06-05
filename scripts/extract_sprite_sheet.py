#!/usr/bin/env python3
"""Extract and stabilize frames from a green-screen chibi sprite sheet."""

from __future__ import annotations

import argparse
import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from PIL import Image


@dataclass(frozen=True)
class ActionSpec:
    name: str
    row: int
    start_col: int
    count: int


DEFAULT_ACTIONS = [
    ActionSpec("idle", 0, 0, 8),
    ActionSpec("talking", 1, 0, 8),
    ActionSpec("thinking", 2, 0, 8),
    ActionSpec("confused", 3, 0, 8),
    ActionSpec("aha", 4, 0, 8),
    ActionSpec("point_right", 5, 0, 8),
    ActionSpec("peek_up", 6, 0, 8),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--cols", type=int, default=8)
    parser.add_argument("--rows", type=int, default=7)
    parser.add_argument("--fps", type=int, default=8)
    parser.add_argument("--preview-bg", default="#181b22")
    return parser.parse_args()


def grid_bounds(length: int, parts: int) -> list[tuple[int, int]]:
    return [(round(i * length / parts), round((i + 1) * length / parts)) for i in range(parts)]


def chroma_key_to_alpha(cell: Image.Image) -> Image.Image:
    rgba = cell.convert("RGBA")
    pixels = rgba.load()
    width, height = rgba.size

    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            is_green = g > 145 and g > r * 1.35 and g > b * 1.35
            if is_green:
                strength = min(255, max(0, int((g - max(r, b)) * 2.1)))
                alpha = 255 - strength
                if alpha < 28:
                    alpha = 0
                pixels[x, y] = (r, g, b, min(a, alpha))
            elif a and g > 100 and g > r * 1.12 and g > b * 1.12:
                # Despill antialiased edges without making the line art transparent.
                neutral_g = max(r, b)
                pixels[x, y] = (r, neutral_g, b, a)

    return rgba


def non_green_mask(image: Image.Image) -> bytearray:
    rgba = image.convert("RGBA")
    pixels = rgba.load()
    width, height = rgba.size
    mask = bytearray(width * height)
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            is_green = g > 145 and g > r * 1.35 and g > b * 1.35
            if a and not is_green:
                mask[y * width + x] = 1
    return mask


def detect_components(image: Image.Image, min_area: int) -> list[dict[str, object]]:
    width, height = image.size
    mask = non_green_mask(image)
    visited = bytearray(width * height)
    components: list[dict[str, object]] = []

    def index(x: int, y: int) -> int:
        return y * width + x

    for y in range(height):
        for x in range(width):
            idx = index(x, y)
            if visited[idx] or not mask[idx]:
                continue

            queue: deque[tuple[int, int]] = deque([(x, y)])
            visited[idx] = 1
            count = 0
            min_x = max_x = x
            min_y = max_y = y

            while queue:
                cx, cy = queue.popleft()
                count += 1
                min_x = min(min_x, cx)
                max_x = max(max_x, cx)
                min_y = min(min_y, cy)
                max_y = max(max_y, cy)
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if nx < 0 or ny < 0 or nx >= width or ny >= height:
                        continue
                    nidx = index(nx, ny)
                    if visited[nidx] or not mask[nidx]:
                        continue
                    visited[nidx] = 1
                    queue.append((nx, ny))

            if count >= min_area:
                bbox = (min_x, min_y, max_x + 1, max_y + 1)
                components.append(
                    {
                        "area": count,
                        "bbox": bbox,
                        "center": ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2),
                    }
                )

    components.sort(key=lambda item: int(item["area"]), reverse=True)
    return components


def detected_grid_cells(
    image: Image.Image, cols: int, rows: int
) -> tuple[dict[tuple[int, int], tuple[int, int, int, int]], dict[str, object]] | None:
    expected = cols * rows
    min_area = max(200, round((image.width / cols) * (image.height / rows) * 0.02))
    components = detect_components(image, min_area)
    if len(components) < expected:
        return None

    selected = components[:expected]
    selected.sort(key=lambda item: (float(item["center"][1]), float(item["center"][0])))
    grouped_rows = [selected[i * cols : (i + 1) * cols] for i in range(rows)]
    grouped_rows = [sorted(row, key=lambda item: float(item["center"][0])) for row in grouped_rows]

    row_centers = [median(float(item["center"][1]) for item in row) for row in grouped_rows]
    y_bounds: list[tuple[int, int]] = []
    for row_index in range(rows):
        top = 0 if row_index == 0 else round((row_centers[row_index - 1] + row_centers[row_index]) / 2)
        bottom = (
            image.height
            if row_index == rows - 1
            else round((row_centers[row_index] + row_centers[row_index + 1]) / 2)
        )
        y_bounds.append((top, bottom))

    cells: dict[tuple[int, int], tuple[int, int, int, int]] = {}
    x_bounds_by_row: list[list[tuple[int, int]]] = []
    component_meta: list[list[dict[str, object]]] = []
    nominal_cell_width = image.width / cols
    nominal_cell_height = image.height / rows
    pad_x = round(nominal_cell_width * 0.16)
    pad_top = max(3, round(nominal_cell_height * 0.035))
    pad_bottom = max(3, round(nominal_cell_height * 0.03))
    for row_index, row in enumerate(grouped_rows):
        x_centers = [float(item["center"][0]) for item in row]
        x_bounds: list[tuple[int, int]] = []
        for col_index in range(cols):
            left = 0 if col_index == 0 else round((x_centers[col_index - 1] + x_centers[col_index]) / 2)
            right = image.width if col_index == cols - 1 else round((x_centers[col_index] + x_centers[col_index + 1]) / 2)
            bbox = row[col_index]["bbox"]
            component_left, component_top, component_right, component_bottom = bbox
            top = max(0, int(component_top) - pad_top)
            bottom = min(image.height, int(component_bottom) + pad_bottom)
            left = max(left, int(component_left) - pad_x)
            right = min(right, int(component_right) + pad_x)
            cells[(row_index, col_index)] = (left, top, right, bottom)
            x_bounds.append((left, right))
        x_bounds_by_row.append(x_bounds)
        component_meta.append(
            [
                {
                    "area": item["area"],
                    "bbox": item["bbox"],
                    "center": [round(float(item["center"][0]), 2), round(float(item["center"][1]), 2)],
                }
                for item in row
            ]
        )

    return cells, {
        "method": "detected-components",
        "component_count": len(components),
        "selected_component_count": expected,
        "min_area": min_area,
        "component_crop_padding": {
            "x": pad_x,
            "top": pad_top,
            "bottom": pad_bottom,
        },
        "row_centers": [round(item, 2) for item in row_centers],
        "x_bounds_by_row": x_bounds_by_row,
        "y_bounds": y_bounds,
        "components": component_meta,
    }


def alpha_bbox(image: Image.Image) -> tuple[int, int, int, int] | None:
    return image.getchannel("A").getbbox()


def remove_tiny_alpha_components(image: Image.Image, min_area: int = 24) -> Image.Image:
    alpha = image.getchannel("A")
    width, height = alpha.size
    data = alpha.load()
    visited = bytearray(width * height)
    output = image.copy()
    output_pixels = output.load()

    def index(x: int, y: int) -> int:
        return y * width + x

    for y in range(height):
        for x in range(width):
            idx = index(x, y)
            if visited[idx] or data[x, y] < 32:
                continue

            queue: deque[tuple[int, int]] = deque([(x, y)])
            component: list[tuple[int, int]] = []
            visited[idx] = 1

            while queue:
                cx, cy = queue.popleft()
                component.append((cx, cy))
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if nx < 0 or ny < 0 or nx >= width or ny >= height:
                        continue
                    nidx = index(nx, ny)
                    if visited[nidx] or data[nx, ny] < 32:
                        continue
                    visited[nidx] = 1
                    queue.append((nx, ny))

            if len(component) < min_area:
                for px, py in component:
                    r, g, b, _ = output_pixels[px, py]
                    output_pixels[px, py] = (r, g, b, 0)

    return output


def largest_component_bbox(image: Image.Image) -> tuple[int, int, int, int] | None:
    alpha = image.getchannel("A")
    width, height = alpha.size
    data = alpha.load()
    visited = bytearray(width * height)
    best_count = 0
    best_bbox: tuple[int, int, int, int] | None = None

    def index(x: int, y: int) -> int:
        return y * width + x

    for y in range(height):
        for x in range(width):
            idx = index(x, y)
            if visited[idx] or data[x, y] < 32:
                continue

            queue: deque[tuple[int, int]] = deque([(x, y)])
            visited[idx] = 1
            count = 0
            min_x = max_x = x
            min_y = max_y = y

            while queue:
                cx, cy = queue.popleft()
                count += 1
                min_x = min(min_x, cx)
                max_x = max(max_x, cx)
                min_y = min(min_y, cy)
                max_y = max(max_y, cy)
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if nx < 0 or ny < 0 or nx >= width or ny >= height:
                        continue
                    nidx = index(nx, ny)
                    if visited[nidx] or data[nx, ny] < 32:
                        continue
                    visited[nidx] = 1
                    queue.append((nx, ny))

            if count > best_count:
                best_count = count
                best_bbox = (min_x, min_y, max_x + 1, max_y + 1)

    return best_bbox


def make_anchor(bbox: tuple[int, int, int, int]) -> tuple[float, float]:
    left, top, right, bottom = bbox
    return ((left + right) / 2, float(bottom))


def stabilize_action(frames: list[Image.Image], padding: int) -> tuple[list[Image.Image], list[dict[str, object]]]:
    bboxes = [alpha_bbox(frame) or (0, 0, frame.width, frame.height) for frame in frames]
    anchor_bboxes = [largest_component_bbox(frame) or bbox for frame, bbox in zip(frames, bboxes)]
    anchors = [make_anchor(bbox) for bbox in anchor_bboxes]
    target_x = median(anchor[0] for anchor in anchors) + padding
    target_y = max(anchor[1] for anchor in anchors) + padding

    extents = []
    for frame, anchor in zip(frames, anchors):
        dx = round(target_x - anchor[0])
        dy = round(target_y - anchor[1])
        extents.append((dx, dy, dx + frame.width, dy + frame.height))

    min_x = min(0, *(item[0] for item in extents))
    min_y = min(0, *(item[1] for item in extents))
    max_x = max(*(item[2] for item in extents))
    max_y = max(*(item[3] for item in extents))
    canvas_size = (max_x - min_x + padding, max_y - min_y + padding)

    stabilized: list[Image.Image] = []
    frame_meta: list[dict[str, object]] = []
    for index, (frame, bbox, anchor_bbox, anchor, extent) in enumerate(
        zip(frames, bboxes, anchor_bboxes, anchors, extents)
    ):
        dx, dy, _, _ = extent
        canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        paste_at = (dx - min_x, dy - min_y)
        canvas.alpha_composite(frame, paste_at)
        stabilized.append(canvas)
        frame_meta.append(
            {
                "index": index,
                "bbox": bbox,
                "anchor_bbox": anchor_bbox,
                "anchor": [round(anchor[0], 2), round(anchor[1], 2)],
                "paste_at": paste_at,
                "canvas_size": canvas_size,
            }
        )

    return stabilized, frame_meta


def composite_for_preview(frame: Image.Image, bg_hex: str) -> Image.Image:
    bg_hex = bg_hex.lstrip("#")
    bg = tuple(int(bg_hex[i : i + 2], 16) for i in (0, 2, 4))
    preview = Image.new("RGBA", frame.size, (*bg, 255))
    preview.alpha_composite(frame)
    return preview.convert("P", palette=Image.Palette.ADAPTIVE)


def save_gif(frames: list[Image.Image], output_path: Path, fps: int, bg_hex: str) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    preview_frames = [composite_for_preview(frame, bg_hex) for frame in frames]
    duration = round(1000 / fps)
    preview_frames[0].save(
        output_path,
        save_all=True,
        append_images=preview_frames[1:],
        duration=duration,
        loop=0,
        disposal=2,
    )


def main() -> None:
    args = parse_args()
    sheet = Image.open(args.input).convert("RGBA")
    detected = detected_grid_cells(sheet, args.cols, args.rows)
    if detected:
        cell_bounds, grid_meta = detected
    else:
        x_bounds = grid_bounds(sheet.width, args.cols)
        y_bounds = grid_bounds(sheet.height, args.rows)
        cell_bounds = {
            (row, col): (x_bounds[col][0], y_bounds[row][0], x_bounds[col][1], y_bounds[row][1])
            for row in range(args.rows)
            for col in range(args.cols)
        }
        grid_meta = {
            "method": "equal-division",
            "x_bounds": x_bounds,
            "y_bounds": y_bounds,
        }
    frame_root = args.output_dir / "frames"
    preview_root = args.output_dir / "previews"
    padding = max(16, round(max(sheet.width / args.cols, sheet.height / args.rows) * 0.18))
    metadata: dict[str, object] = {
        "source": str(args.input),
        "source_size": [sheet.width, sheet.height],
        "grid": {"cols": args.cols, "rows": args.rows, **grid_meta},
        "actions": {},
    }

    for action in DEFAULT_ACTIONS:
        raw_frames: list[Image.Image] = []
        for offset in range(action.count):
            col = action.start_col + offset
            left, top, right, bottom = cell_bounds[(action.row, col)]
            raw = sheet.crop((left, top, right, bottom))
            raw_frames.append(remove_tiny_alpha_components(chroma_key_to_alpha(raw)))

        stabilized, frame_meta = stabilize_action(raw_frames, padding)
        action_dir = frame_root / action.name
        action_dir.mkdir(parents=True, exist_ok=True)
        for index, frame in enumerate(stabilized):
            frame.save(action_dir / f"{action.name}_{index:02d}.png")

        save_gif(stabilized, preview_root / f"{action.name}.gif", args.fps, args.preview_bg)
        metadata["actions"][action.name] = {
            "row": action.row,
            "start_col": action.start_col,
            "count": action.count,
            "frames_dir": str(action_dir),
            "preview": str(preview_root / f"{action.name}.gif"),
            "frames": frame_meta,
        }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "metadata.json").open("w", encoding="utf-8") as file:
        json.dump(metadata, file, ensure_ascii=False, indent=2)

    print(args.output_dir)


if __name__ == "__main__":
    main()
