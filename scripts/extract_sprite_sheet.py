#!/usr/bin/env python3
"""Extract and stabilize frames from a green-screen chibi sprite sheet."""

from __future__ import annotations

import argparse
import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw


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
    parser.add_argument(
        "--trim-top-after-first-row",
        type=int,
        default=0,
        help="Crop this many pixels from the top of rows after row 0 before alpha cleanup.",
    )
    return parser.parse_args()


def grid_bounds(length: int, parts: int) -> list[tuple[int, int]]:
    return [(round(i * length / parts), round((i + 1) * length / parts)) for i in range(parts)]


def is_green_pixel(r: int, g: int, b: int) -> bool:
    bright_green = g > 145 and g > r * 1.35 and g > b * 1.35
    dark_green_seam = g > 45 and r < 90 and b < 130 and g > r * 1.5 and g > b * 1.05
    return bright_green or dark_green_seam


def chroma_key_to_alpha(cell: Image.Image) -> Image.Image:
    rgba = cell.convert("RGBA")
    pixels = rgba.load()
    width, height = rgba.size

    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if is_green_pixel(r, g, b):
                strength = min(255, max(0, int((g - max(r, b)) * 2.1)))
                alpha = 255 - strength
                if alpha < 28 or (g > 45 and r < 90 and b < 130):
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
            if a and not is_green_pixel(r, g, b):
                mask[y * width + x] = 1
    return mask


def detect_components(image: Image.Image, min_area: int) -> list[dict[str, object]]:
    width, height = image.size
    rgba = image.convert("RGBA")
    pixels = rgba.load()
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
            rgb_sum = [0, 0, 0]
            min_x = max_x = x
            min_y = max_y = y

            while queue:
                cx, cy = queue.popleft()
                count += 1
                r, g, b, _ = pixels[cx, cy]
                rgb_sum[0] += r
                rgb_sum[1] += g
                rgb_sum[2] += b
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
                        "mean_rgb": tuple(round(channel / count) for channel in rgb_sum),
                    }
                )

    components.sort(key=lambda item: int(item["area"]), reverse=True)
    return components


def is_sparkle_component(component: dict[str, object]) -> bool:
    mean_r, mean_g, mean_b = component.get("mean_rgb", (0, 0, 0))
    return (
        mean_r >= 170 and mean_g >= 170 and mean_b <= 180
    ) or (
        mean_r >= 205 and mean_g >= 205 and mean_b >= 185
    )


def detected_grid_cells(
    image: Image.Image, cols: int, rows: int
) -> tuple[dict[tuple[int, int], tuple[int, int, int, int]], dict[str, object]] | None:
    expected = cols * rows
    min_area = max(200, round((image.width / cols) * (image.height / rows) * 0.02))
    effect_min_area = 18
    components = detect_components(image, min_area)
    effect_components = [
        component
        for component in detect_components(image, effect_min_area)
        if int(component["area"]) < min_area
    ]

    y_bounds: list[tuple[int, int]] = []
    nominal_cell_width = image.width / cols
    nominal_cell_height = image.height / rows
    row_gap_threshold = nominal_cell_height * 0.45

    components_by_y = sorted(components, key=lambda item: (float(item["center"][1]), float(item["center"][0])))
    row_clusters: list[list[dict[str, object]]] = []
    for component in components_by_y:
        if not row_clusters:
            row_clusters.append([component])
            continue
        current_center = float(component["center"][1])
        previous_center = median(float(item["center"][1]) for item in row_clusters[-1])
        if current_center - previous_center <= row_gap_threshold:
            row_clusters[-1].append(component)
        else:
            row_clusters.append([component])

    if len(row_clusters) == rows and any(len(row) >= cols for row in row_clusters):
        grouped_rows: list[list[dict[str, object]]] = []
        full_rows: list[list[dict[str, object]]] = []
        for row in row_clusters:
            if len(row) >= cols:
                selected = sorted(row, key=lambda item: int(item["area"]), reverse=True)[:cols]
                selected = sorted(selected, key=lambda item: float(item["center"][0]))
                full_rows.append(selected)
            else:
                selected = sorted(row, key=lambda item: float(item["center"][0]))
            grouped_rows.append(selected)

        column_centers = [
            median(float(row[col_index]["center"][0]) for row in full_rows)
            for col_index in range(cols)
        ]
        fallback_x_bounds: list[tuple[int, int]] = []
        for col_index in range(cols):
            left = 0 if col_index == 0 else round((column_centers[col_index - 1] + column_centers[col_index]) / 2)
            right = (
                image.width
                if col_index == cols - 1
                else round((column_centers[col_index] + column_centers[col_index + 1]) / 2)
            )
            fallback_x_bounds.append((left, right))

        row_centers = [median(float(item["center"][1]) for item in row) for row in grouped_rows]
        row_has_full_components = [len(row) >= cols for row in grouped_rows]
    else:
        if len(components) < expected:
            return None

        selected = components[:expected]
        selected.sort(key=lambda item: (float(item["center"][1]), float(item["center"][0])))
        grouped_rows = [selected[i * cols : (i + 1) * cols] for i in range(rows)]
        grouped_rows = [sorted(row, key=lambda item: float(item["center"][0])) for row in grouped_rows]
        row_centers = [median(float(item["center"][1]) for item in row) for row in grouped_rows]
        column_centers = [
            median(float(row[col_index]["center"][0]) for row in grouped_rows)
            for col_index in range(cols)
        ]
        row_has_full_components = [True] * rows
        fallback_x_bounds = []
        for col_index in range(cols):
            left = 0 if col_index == 0 else round((column_centers[col_index - 1] + column_centers[col_index]) / 2)
            right = (
                image.width
                if col_index == cols - 1
                else round((column_centers[col_index] + column_centers[col_index + 1]) / 2)
            )
            fallback_x_bounds.append((left, right))

    row_tops = [min(int(item["bbox"][1]) for item in row) for row in grouped_rows]
    row_bottoms = [max(int(item["bbox"][3]) for item in row) for row in grouped_rows]
    for row_index in range(rows):
        top = 0 if row_index == 0 else round((row_bottoms[row_index - 1] + row_tops[row_index]) / 2)
        bottom = (
            image.height
            if row_index == rows - 1
            else round((row_bottoms[row_index] + row_tops[row_index + 1]) / 2)
        )
        y_bounds.append((top, bottom))

    cells: dict[tuple[int, int], tuple[int, int, int, int]] = {}
    x_bounds_by_row: list[list[tuple[int, int]]] = []
    component_meta: list[list[dict[str, object]]] = []
    for row_index, row in enumerate(grouped_rows):
        x_bounds: list[tuple[int, int]] = []
        top, bottom = y_bounds[row_index]
        if row_has_full_components[row_index]:
            x_centers = [float(item["center"][0]) for item in row]
            for col_index in range(cols):
                left = 0 if col_index == 0 else round((x_centers[col_index - 1] + x_centers[col_index]) / 2)
                right = image.width if col_index == cols - 1 else round((x_centers[col_index] + x_centers[col_index + 1]) / 2)
                cells[(row_index, col_index)] = (left, top, right, bottom)
                x_bounds.append((left, right))
        else:
            for col_index in range(cols):
                left, right = fallback_x_bounds[col_index]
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

    action_by_row = {action.row: action.name for action in DEFAULT_ACTIONS}
    effect_pad = 4
    assigned_effects: list[dict[str, object]] = []
    for component in effect_components:
        center_x, center_y = component["center"]
        row_index = next(
            (index for index, (top, bottom) in enumerate(y_bounds) if top <= center_y < bottom),
            None,
        )
        if row_index is None or action_by_row.get(row_index) != "aha" or not is_sparkle_component(component):
            continue

        col_index = min(range(cols), key=lambda index: abs(float(center_x) - column_centers[index]))
        left, top, right, bottom = cells[(row_index, col_index)]
        bbox_left, bbox_top, bbox_right, bbox_bottom = component["bbox"]
        cells[(row_index, col_index)] = (
            max(0, min(left, int(bbox_left) - effect_pad)),
            max(0, min(top, int(bbox_top) - effect_pad)),
            min(image.width, max(right, int(bbox_right) + effect_pad)),
            min(image.height, max(bottom, int(bbox_bottom) + effect_pad)),
        )
        assigned_effects.append(
            {
                "row": row_index,
                "col": col_index,
                "area": component["area"],
                "bbox": component["bbox"],
                "center": [round(float(center_x), 2), round(float(center_y), 2)],
            }
        )

    x_bounds_by_row = [
        [(cells[(row_index, col_index)][0], cells[(row_index, col_index)][2]) for col_index in range(cols)]
        for row_index in range(rows)
    ]

    return cells, {
        "method": "detected-components",
        "component_count": len(components),
        "effect_component_count": len(effect_components),
        "selected_component_count": sum(min(len(row), cols) for row in grouped_rows),
        "min_area": min_area,
        "effect_min_area": effect_min_area,
        "assigned_effect_count": len(assigned_effects),
        "assigned_effects": assigned_effects,
        "row_component_counts": [len(row) for row in grouped_rows],
        "row_has_full_components": row_has_full_components,
        "column_centers": [round(item, 2) for item in column_centers],
        "fallback_x_bounds": fallback_x_bounds,
        "row_centers": [round(item, 2) for item in row_centers],
        "row_tops": row_tops,
        "row_bottoms": row_bottoms,
        "x_bounds_by_row": x_bounds_by_row,
        "y_bounds": y_bounds,
        "components": component_meta,
    }


def alpha_bbox(image: Image.Image) -> tuple[int, int, int, int] | None:
    return image.getchannel("A").getbbox()


def trim_to_alpha(image: Image.Image, padding: int) -> Image.Image:
    bbox = alpha_bbox(image)
    if not bbox:
        return image
    left, top, right, bottom = bbox
    return image.crop(
        (
            max(0, left - padding),
            max(0, top - padding),
            min(image.width, right + padding),
            min(image.height, bottom + padding),
        )
    )


def filter_alpha_components(image: Image.Image, action_name: str, min_area: int = 24) -> Image.Image:
    alpha = image.getchannel("A")
    width, height = alpha.size
    data = alpha.load()
    visited = bytearray(width * height)
    output = image.copy()
    output_pixels = output.load()

    def index(x: int, y: int) -> int:
        return y * width + x

    components: list[dict[str, object]] = []

    for y in range(height):
        for x in range(width):
            idx = index(x, y)
            if visited[idx] or data[x, y] < 32:
                continue

            queue: deque[tuple[int, int]] = deque([(x, y)])
            component: list[tuple[int, int]] = []
            visited[idx] = 1
            min_x = max_x = x
            min_y = max_y = y

            while queue:
                cx, cy = queue.popleft()
                component.append((cx, cy))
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

            pixel_count = len(component)
            mean_rgb = tuple(
                round(sum(output_pixels[px, py][channel] for px, py in component) / pixel_count)
                for channel in range(3)
            )
            components.append(
                {
                    "points": component,
                    "area": pixel_count,
                    "bbox": (min_x, min_y, max_x + 1, max_y + 1),
                    "center": ((min_x + max_x + 1) / 2, (min_y + max_y + 1) / 2),
                    "mean_rgb": mean_rgb,
                }
            )

    if not components:
        return output

    components.sort(key=lambda item: int(item["area"]), reverse=True)
    main_area = int(components[0]["area"])
    large_area = max(220, round(main_area * 0.04))

    keep_ids: set[int] = set()
    for component_index, component in enumerate(components):
        area = int(component["area"])
        bbox = component["bbox"]
        touches_side_edge = bbox[0] <= 1 or bbox[2] >= width - 1
        mean_r, mean_g, mean_b = component["mean_rgb"]
        is_dark_peek_line = (
            action_name == "peek_up"
            and mean_r < 90
            and mean_g < 110
            and mean_b < 110
            and bbox[3] - bbox[1] <= 8
        )

        keep = area >= min_area and (
            area >= large_area
            or not touches_side_edge
            or (action_name == "aha" and is_sparkle_component(component))
            or is_dark_peek_line
        )

        if keep:
            keep_ids.add(component_index)

    for component_index, component in enumerate(components):
        if component_index in keep_ids:
            continue
        for px, py in component["points"]:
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


def save_all_actions_gif(
    actions: list[str], frames_by_action: dict[str, list[Image.Image]], output_path: Path, fps: int, bg_hex: str
) -> None:
    cell_width = max(max(frame.width for frame in frames_by_action[action]) for action in actions) + 18
    cell_height = max(max(frame.height for frame in frames_by_action[action]) for action in actions) + 42
    bg_hex = bg_hex.lstrip("#")
    bg = tuple(int(bg_hex[i : i + 2], 16) for i in (0, 2, 4))
    preview_frames: list[Image.Image] = []
    frame_count = max(len(frames_by_action[action]) for action in actions)

    for frame_index in range(frame_count):
        canvas = Image.new("RGBA", (cell_width * len(actions), cell_height), (*bg, 255))
        draw = ImageDraw.Draw(canvas)
        for action_index, action in enumerate(actions):
            frames = frames_by_action[action]
            frame = frames[frame_index % len(frames)]
            x = action_index * cell_width + (cell_width - frame.width) // 2
            y = 28 + (cell_height - 28 - frame.height) // 2
            canvas.alpha_composite(frame, (x, y))
            draw.text((action_index * cell_width + 8, 6), action, fill=(220, 225, 235, 255))
        preview_frames.append(canvas.convert("P", palette=Image.Palette.ADAPTIVE))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    preview_frames[0].save(
        output_path,
        save_all=True,
        append_images=preview_frames[1:],
        duration=round(1000 / fps),
        loop=0,
        disposal=2,
    )


def save_contact_sheet(
    actions: list[str], frames_by_action: dict[str, list[Image.Image]], output_path: Path, bg_hex: str
) -> None:
    cell_width = max(frame.width for frames in frames_by_action.values() for frame in frames) + 24
    cell_height = max(frame.height for frames in frames_by_action.values() for frame in frames) + 44
    label_width = 94
    max_frame_count = max(len(frames_by_action[action]) for action in actions)
    bg_hex = bg_hex.lstrip("#")
    bg = tuple(int(bg_hex[i : i + 2], 16) for i in (0, 2, 4))
    canvas = Image.new("RGBA", (label_width + cell_width * max_frame_count, cell_height * len(actions)), (*bg, 255))
    draw = ImageDraw.Draw(canvas)

    for action_index, action in enumerate(actions):
        draw.text((8, action_index * cell_height + 12), action, fill=(225, 230, 240, 255))
        for frame_index, frame in enumerate(frames_by_action[action]):
            x = label_width + frame_index * cell_width + (cell_width - frame.width) // 2
            y = action_index * cell_height + 28 + (cell_height - 28 - frame.height) // 2
            canvas.alpha_composite(frame, (x, y))
            draw.text(
                (label_width + frame_index * cell_width + 6, action_index * cell_height + 8),
                str(frame_index),
                fill=(150, 160, 175, 255),
            )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(output_path)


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
    frame_trim_padding = max(4, round(max(sheet.width / args.cols, sheet.height / args.rows) * 0.04))
    metadata: dict[str, object] = {
        "source": str(args.input),
        "source_size": [sheet.width, sheet.height],
        "grid": {"cols": args.cols, "rows": args.rows, **grid_meta},
        "actions": {},
    }

    frames_by_action: dict[str, list[Image.Image]] = {}
    action_names: list[str] = []

    for action in DEFAULT_ACTIONS:
        raw_frames: list[Image.Image] = []
        for offset in range(action.count):
            col = action.start_col + offset
            left, top, right, bottom = cell_bounds[(action.row, col)]
            raw = sheet.crop((left, top, right, bottom))
            if action.row > 0 and args.trim_top_after_first_row:
                trim = min(args.trim_top_after_first_row, raw.height - 1)
                raw = raw.crop((0, trim, raw.width, raw.height))
            keyed = chroma_key_to_alpha(raw)
            filtered = filter_alpha_components(keyed, action.name)
            raw_frames.append(trim_to_alpha(filtered, frame_trim_padding))

        stabilized, frame_meta = stabilize_action(raw_frames, padding)
        action_dir = frame_root / action.name
        action_dir.mkdir(parents=True, exist_ok=True)
        for index, frame in enumerate(stabilized):
            frame.save(action_dir / f"{action.name}_{index:02d}.png")

        save_gif(stabilized, preview_root / f"{action.name}.gif", args.fps, args.preview_bg)
        frames_by_action[action.name] = stabilized
        action_names.append(action.name)
        metadata["actions"][action.name] = {
            "row": action.row,
            "start_col": action.start_col,
            "count": action.count,
            "frames_dir": str(action_dir),
            "preview": str(preview_root / f"{action.name}.gif"),
            "frames": frame_meta,
        }

    save_all_actions_gif(action_names, frames_by_action, preview_root / "all_actions.gif", args.fps, args.preview_bg)
    save_contact_sheet(action_names, frames_by_action, preview_root / "contact_sheet.png", args.preview_bg)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "metadata.json").open("w", encoding="utf-8") as file:
        json.dump(metadata, file, ensure_ascii=False, indent=2)

    print(args.output_dir)


if __name__ == "__main__":
    main()
