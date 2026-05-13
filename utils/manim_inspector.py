#!/usr/bin/env python3
"""
Manim Scene Inspector - Spatial analysis and validation tool.

Detects:
- Elements outside frame bounds
- Overlapping elements (with smart filtering)
- Text that's too small to read
- Issues during animations, sampled at multiple alphas
"""

import sys
import os
import importlib.util
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from manim import *


@dataclass
class SpatialIssue:
    """Represents a detected spatial problem."""
    category: str  # OUT_OF_BOUNDS, OVERLAP, ILLEGIBLE
    severity: str  # ERROR, WARNING
    message: str
    mobject_name: str
    frame_time: float = 0.0
    suggestion: str = ""

    def __str__(self):
        time_str = f" [t={self.frame_time:.2f}s]" if self.frame_time > 0 else ""
        sug_str = f"\n    → {self.suggestion}" if self.suggestion else ""
        return f"[{self.severity}] {self.category}{time_str}: {self.message}{sug_str}"


# Number of alpha samples per animation, including endpoints (0.0 and 1.0).
ANIMATION_SAMPLES = 5

# Thresholds
MIN_TEXT_HEIGHT = 0.2          # bbox height fallback when no font_size
MIN_FONT_SIZE = 18             # points; anything below is hard to read
BOUNDS_MARGIN = 0.1            # tolerance before flagging out-of-bounds
OVERLAP_FRACTION = 0.25        # overlap area / smaller-bbox area


def _flatten_animations(animations):
    """Recursively expand AnimationGroup / Succession into a flat list."""
    flat = []
    for anim in animations:
        if isinstance(anim, AnimationGroup):
            flat.extend(_flatten_animations(anim.animations))
        else:
            flat.append(anim)
    return flat


def _animation_mobjects(anim):
    """Mobjects an animation introduces or targets."""
    out = []
    if getattr(anim, "mobject", None) is not None:
        out.append(anim.mobject)
    if getattr(anim, "target_mobject", None) is not None:
        out.append(anim.target_mobject)
    return out


def _get_tight_bbox(mob) -> Optional[Tuple[float, float, float, float]]:
    """Tight axis-aligned bounding box from raw points (handles rotation)."""
    try:
        points = None
        if hasattr(mob, "get_all_points"):
            points = mob.get_all_points()
        if points is None or len(points) == 0:
            min_corner = mob.get_critical_point(DL)
            max_corner = mob.get_critical_point(UR)
            return (min_corner[0], min_corner[1], max_corner[0], max_corner[1])
        xs = points[:, 0]
        ys = points[:, 1]
        return (float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max()))
    except Exception:
        return None


def _get_mobject_name(mob) -> str:
    """Readable name for reporting."""
    if hasattr(mob, "name") and mob.name and mob.name != mob.__class__.__name__:
        return mob.name

    text_content = None
    if isinstance(mob, Text):
        text_content = getattr(mob, "original_text", None) or getattr(mob, "text", None)
    elif isinstance(mob, (Tex, MathTex)):
        text_content = getattr(mob, "tex_string", None)

    if text_content:
        preview = text_content[:25] + "..." if len(text_content) > 25 else text_content
        preview = preview.replace("\n", "\\n").replace('"', '\\"')
        return f'{mob.__class__.__name__}("{preview}")'

    # For generic groups, summarize their children to make warnings recognizable.
    try:
        is_group = isinstance(mob, (VGroup, Group))
    except NameError:
        is_group = isinstance(mob, VGroup)
    if is_group and getattr(mob, "submobjects", None):
        from collections import Counter
        counts = Counter(type(s).__name__ for s in mob.submobjects)
        parts = [f"{cls}×{n}" if n > 1 else cls for cls, n in counts.most_common(3)]
        suffix = ",..." if len(counts) > 3 else ""
        return f"{mob.__class__.__name__}[{', '.join(parts)}{suffix}]_{id(mob) % 10000}"

    return f"{mob.__class__.__name__}_{id(mob) % 10000}"


def _safe_float(val) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except Exception:
        return None


def _effective_fill(mob) -> float:
    """Mobjects without `fill_opacity` (e.g. ImageMobject) are treated as opaque."""
    if not hasattr(mob, "fill_opacity"):
        return 1.0
    val = _safe_float(getattr(mob, "fill_opacity", None))
    return val if val is not None else 0.0


def _stroke_opacity(mob) -> float:
    val = _safe_float(getattr(mob, "stroke_opacity", None))
    return val if val is not None else 0.0


def _get_visibility(mob) -> float:
    """Effective visibility (max of fill and stroke opacity), via attribute access."""
    has_fill = hasattr(mob, "fill_opacity")
    has_stroke = hasattr(mob, "stroke_opacity")
    if not has_fill and not has_stroke:
        return 1.0  # ImageMobject and similar — assume visible if rendered.
    fill = _safe_float(getattr(mob, "fill_opacity", None)) or 0.0
    stroke = _safe_float(getattr(mob, "stroke_opacity", None)) or 0.0
    return max(fill, stroke)


def _connector_endpoints(top) -> List[Tuple[float, float]]:
    """For connector-like top mobjects (Line/Arrow groups), return endpoint xy pairs."""
    if hasattr(top, "family_members_with_points"):
        family = top.family_members_with_points()
    else:
        family = [top]
    line_types = ()
    for name in ("Line", "Arrow", "DoubleArrow", "Vector", "DashedLine"):
        cls = globals().get(name)
        if isinstance(cls, type):
            line_types += (cls,)
    if not line_types:
        return []
    endpoints: List[Tuple[float, float]] = []
    for mob in family:
        if not isinstance(mob, line_types):
            continue
        try:
            s = mob.get_start()
            e = mob.get_end()
            endpoints.append((float(s[0]), float(s[1])))
            endpoints.append((float(e[0]), float(e[1])))
        except Exception:
            continue
    return endpoints


def _has_background_rectangle(mob) -> bool:
    """True if the mobject carries a BackgroundRectangle submobject."""
    try:
        bg_cls = BackgroundRectangle
    except NameError:
        return False
    if not hasattr(mob, "submobjects"):
        return False
    for sub in mob.submobjects:
        if isinstance(sub, bg_cls):
            return True
    return False


def _is_intentional_overlay(a, b) -> bool:
    """
    Heuristic: `a` is intentionally drawn on top of `b` if its bbox is fully
    contained inside `b` (or near-coincident with `b`) AND it carries one of
    these "I meant this" signals:
      - explicit BackgroundRectangle on text
      - higher z_index than `b`
      - text with z_index >= b
      - translucent fill (0 < fill < 0.95): decorative overlay panel
      - stroke-only (fill ~ 0, stroke > 0): grid lines, outlines on top of art

    Near-coincident bboxes (IoU > 0.9) trigger the same suppression — covers
    cases like patch grid `v_lines` vs `h_lines` where neither strictly
    contains the other but both decorate the same region.
    """
    abox = a.get("bbox")
    bbox = b.get("bbox")
    if abox is None or bbox is None:
        return False
    ax0, ay0, ax1, ay1 = abox
    bx0, by0, bx1, by1 = bbox
    eps = 0.05  # slack for rounding / stroke width

    # Connector pattern: a is a Line/Arrow group whose endpoint lands inside b.
    # That's an intentional connection (e.g. attention lines from CLS to tiles).
    endpoints = a.get("endpoints", [])
    for px, py in endpoints:
        if (bx0 - eps <= px <= bx1 + eps
                and by0 - eps <= py <= by1 + eps):
            return True

    contained = (
        ax0 >= bx0 - eps
        and ay0 >= by0 - eps
        and ax1 <= bx1 + eps
        and ay1 <= by1 + eps
    )
    inter_x = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    inter_y = max(0.0, min(ay1, by1) - max(ay0, by0))
    inter = inter_x * inter_y
    a_area = max((ax1 - ax0) * (ay1 - ay0), 1e-9)
    b_area = max((bx1 - bx0) * (by1 - by0), 1e-9)
    union = a_area + b_area - inter
    iou = inter / union if union > 0 else 0.0
    near_coincident = iou > 0.9
    if not (contained or near_coincident):
        return False

    if a.get("is_text") and a.get("has_background"):
        return True

    az = a.get("z_index", 0)
    bz = b.get("z_index", 0)
    if az > bz:
        return True
    if a.get("is_text") and az >= bz:
        return True

    eff_fill = a.get("effective_fill", 1.0)
    stroke = a.get("stroke_opacity", 0.0)
    # Translucent or stroke-only mobjects sitting inside another are decorative overlays.
    if eff_fill < 0.95 and (eff_fill > 0 or stroke > 0):
        return True

    return False


def _get_camera_frame(scene) -> Tuple[float, float]:
    """Width and height of the visible camera frame in world units."""
    try:
        # MovingCameraScene exposes a `frame` mobject whose size reflects zoom.
        if hasattr(scene.camera, "frame"):
            frame = scene.camera.frame
            return (float(frame.width), float(frame.height))
    except Exception:
        pass
    try:
        return (float(scene.camera.frame_width), float(scene.camera.frame_height))
    except Exception:
        return (float(config.frame_width), float(config.frame_height))


def _build_inspector_class(scene_class):
    """Dynamically subclass scene_class so play/wait capture snapshots."""

    class _Inspected(scene_class):
        def setup(self):
            self._inspector_snapshots: List[dict] = []
            self._inspector_time: float = 0.0
            super().setup()

        def play(self, *animations, **kwargs):
            run_time = kwargs.get("run_time", 1.0)
            anims = _flatten_animations(animations)

            # Make sure animation targets are present before begin().
            for anim in anims:
                for mob in _animation_mobjects(anim):
                    if mob is not None and mob not in self.mobjects:
                        self.add(mob)

            for anim in anims:
                try:
                    anim.begin()
                except Exception:
                    pass

            # Pre-animation snapshot. Marked "pre" (not "settled") because we
            # have already inserted FadeIn / Transform targets into the scene,
            # which haven't yet been zeroed by anim.begin() — running overlap
            # against this state produces spurious cross-fade warnings.
            self._capture_snapshot(kind="pre")

            steps = max(ANIMATION_SAMPLES - 1, 1)
            # Mid-animation samples (alphas 1/steps .. (steps-1)/steps).
            for i in range(1, steps):
                alpha = i / steps
                for anim in anims:
                    try:
                        anim.interpolate(alpha)
                    except Exception:
                        pass
                self._inspector_time += run_time / steps
                self._capture_snapshot(kind="interp")

            # Final state: interpolate(1.0), finish, and clean_up so removed
            # mobjects (FadeOut, ReplacementTransform's source) actually leave
            # self.mobjects before we snapshot.
            for anim in anims:
                try:
                    anim.interpolate(1.0)
                except Exception:
                    pass
                try:
                    anim.finish()
                except Exception:
                    pass
                try:
                    anim.clean_up_from_scene(self)
                except Exception:
                    pass
                # Belt-and-suspenders: some Manim versions skip removal in
                # clean_up_from_scene depending on animation flow. Force it.
                try:
                    is_remover = getattr(anim, "is_remover", None)
                    remover_flag = (
                        bool(is_remover()) if callable(is_remover)
                        else bool(getattr(anim, "remover", False))
                    )
                    if remover_flag:
                        target = getattr(anim, "mobject", None)
                        if target is not None and target in self.mobjects:
                            self.remove(target)
                except Exception:
                    pass
            self._inspector_time += run_time / steps
            self._capture_snapshot(kind="settled")

        def wait(self, duration=1.0, **kwargs):
            self._inspector_time += duration
            self._capture_snapshot(kind="settled")

        def _capture_snapshot(self, kind: str = "settled"):
            entries: List[dict] = []
            tops: List[dict] = []
            for top in list(self.mobjects):
                root_id = id(top)
                if hasattr(top, "family_members_with_points"):
                    family = top.family_members_with_points()
                else:
                    family = [top]

                top_bbox: Optional[Tuple[float, float, float, float]] = None
                top_opacity = 0.0
                top_eff_fill = 0.0
                top_stroke = 0.0
                for mob in family:
                    bbox = _get_tight_bbox(mob)
                    opacity = _get_visibility(mob)
                    entries.append({
                        "mobject": mob,
                        "bbox": bbox,
                        "name": _get_mobject_name(mob),
                        "opacity": opacity,
                        "is_text": isinstance(mob, (Text, Tex, MathTex, MarkupText)),
                        "font_size": getattr(mob, "font_size", None),
                        "root_group": root_id,
                    })
                    if bbox is not None:
                        if top_bbox is None:
                            top_bbox = bbox
                        else:
                            top_bbox = (
                                min(top_bbox[0], bbox[0]),
                                min(top_bbox[1], bbox[1]),
                                max(top_bbox[2], bbox[2]),
                                max(top_bbox[3], bbox[3]),
                            )
                    if opacity > top_opacity:
                        top_opacity = opacity
                    f = _effective_fill(mob)
                    if f > top_eff_fill:
                        top_eff_fill = f
                    s = _stroke_opacity(mob)
                    if s > top_stroke:
                        top_stroke = s

                tops.append({
                    "name": _get_mobject_name(top),
                    "bbox": top_bbox,
                    "opacity": top_opacity,
                    "is_text": isinstance(top, (Text, Tex, MathTex, MarkupText)),
                    "z_index": getattr(top, "z_index", 0),
                    "has_background": _has_background_rectangle(top),
                    "effective_fill": top_eff_fill,
                    "stroke_opacity": top_stroke,
                    "endpoints": _connector_endpoints(top),
                })

            fw, fh = _get_camera_frame(self)
            self._inspector_snapshots.append({
                "time": self._inspector_time,
                "entries": entries,
                "tops": tops,
                "frame_width": fw,
                "frame_height": fh,
                "kind": kind,
            })

    _Inspected.__name__ = f"_Inspected_{scene_class.__name__}"
    _Inspected.__qualname__ = _Inspected.__name__
    return _Inspected


def analyze_snapshots(inspector) -> List[SpatialIssue]:
    """Walk all snapshots and emit deduplicated issues."""
    issues: List[SpatialIssue] = []
    seen: Set[str] = set()

    for snap in inspector._inspector_snapshots:
        time = snap["time"]
        entries = snap["entries"]
        fw_half = snap["frame_width"] / 2.0
        fh_half = snap["frame_height"] / 2.0

        # --- Bounds + legibility: per submobject ---
        for entry in entries:
            bbox = entry["bbox"]
            if bbox is None or entry["opacity"] <= 0:
                continue
            min_x, min_y, max_x, max_y = bbox
            name = entry["name"]

            # Out of bounds
            key = f"bounds_{name}"
            if key not in seen:
                out_left = min_x < -(fw_half + BOUNDS_MARGIN)
                out_right = max_x > (fw_half + BOUNDS_MARGIN)
                out_bottom = min_y < -(fh_half + BOUNDS_MARGIN)
                out_top = max_y > (fh_half + BOUNDS_MARGIN)
                if any([out_left, out_right, out_bottom, out_top]):
                    directions = []
                    shifts = []
                    if out_left:
                        directions.append("left")
                        shifts.append(f".shift(RIGHT * {abs(min_x + fw_half):.2f})")
                    if out_right:
                        directions.append("right")
                        shifts.append(f".shift(LEFT * {abs(max_x - fw_half):.2f})")
                    if out_bottom:
                        directions.append("bottom")
                        shifts.append(f".shift(UP * {abs(min_y + fh_half):.2f})")
                    if out_top:
                        directions.append("top")
                        shifts.append(f".shift(DOWN * {abs(max_y - fh_half):.2f})")
                    issues.append(SpatialIssue(
                        category="OUT_OF_BOUNDS",
                        severity="ERROR",
                        message=f"{name} exceeds frame on {', '.join(directions)}",
                        mobject_name=name,
                        frame_time=time,
                        suggestion=f"Try: {name}" + "".join(shifts),
                    ))
                    seen.add(key)

            # Legibility: prefer font_size, fall back to bbox height.
            if entry["is_text"]:
                key = f"legible_{name}"
                if key not in seen:
                    fs = entry["font_size"]
                    height = max_y - min_y
                    too_small = False
                    msg = ""
                    fix = ""
                    if fs is not None and fs < MIN_FONT_SIZE:
                        too_small = True
                        msg = f"{name} font_size={fs:.0f} is below {MIN_FONT_SIZE}"
                        fix = f"Try: set font_size={MIN_FONT_SIZE} or larger"
                    elif fs is None and height < MIN_TEXT_HEIGHT:
                        too_small = True
                        scale = MIN_TEXT_HEIGHT / max(height, 1e-3)
                        msg = (
                            f"{name} bbox height={height:.2f} is below "
                            f"{MIN_TEXT_HEIGHT}"
                        )
                        fix = f"Try: {name}.scale({scale:.2f})"
                    if too_small:
                        issues.append(SpatialIssue(
                            category="ILLEGIBLE",
                            severity="WARNING",
                            message=msg,
                            mobject_name=name,
                            frame_time=time,
                            suggestion=fix,
                        ))
                        seen.add(key)

        # --- Overlap: settled snapshots only (skip mid-animation cross-fades) ---
        if snap.get("kind") != "settled":
            continue
        top_entries = snap["tops"]
        for i, a in enumerate(top_entries):
            if a["bbox"] is None or a["opacity"] <= 0:
                continue
            for j in range(i + 1, len(top_entries)):
                b = top_entries[j]
                if b["bbox"] is None or b["opacity"] <= 0:
                    continue
                ax0, ay0, ax1, ay1 = a["bbox"]
                bx0, by0, bx1, by1 = b["bbox"]
                ox = max(0.0, min(ax1, bx1) - max(ax0, bx0))
                oy = max(0.0, min(ay1, by1) - max(ay0, by0))
                area = ox * oy
                if area <= 0:
                    continue
                a_area = max((ax1 - ax0) * (ay1 - ay0), 1e-6)
                b_area = max((bx1 - bx0) * (by1 - by0), 1e-6)
                frac = area / min(a_area, b_area)
                if frac < OVERLAP_FRACTION:
                    continue
                # Suppress intentional text overlays (titles, labels, callouts).
                if _is_intentional_overlay(a, b) or _is_intentional_overlay(b, a):
                    continue
                key = (
                    f"overlap_{min(a['name'], b['name'])}"
                    f"_{max(a['name'], b['name'])}"
                )
                if key in seen:
                    continue
                cx_a = (ax0 + ax1) / 2.0
                cy_a = (ay0 + ay1) / 2.0
                cx_b = (bx0 + bx1) / 2.0
                cy_b = (by0 + by1) / 2.0
                dx = cx_a - cx_b
                dy = cy_a - cy_b
                if abs(dx) >= abs(dy):
                    direction = "RIGHT" if dx >= 0 else "LEFT"
                    amount = ox / 2.0 + 0.3
                else:
                    direction = "UP" if dy >= 0 else "DOWN"
                    amount = oy / 2.0 + 0.3
                issues.append(SpatialIssue(
                    category="OVERLAP",
                    severity="WARNING",
                    message=(
                        f"{a['name']} overlaps {b['name']} "
                        f"({frac * 100:.0f}% of smaller bbox)"
                    ),
                    mobject_name=a["name"],
                    frame_time=time,
                    suggestion=f"Try: {a['name']}.shift({direction} * {amount:.2f})",
                ))
                seen.add(key)

    return issues


def inspect_scene(file_path: str, scene_name: str = None) -> List[SpatialIssue]:
    """Load a Manim file, run the inspector, and report issues."""
    module_name = os.path.basename(file_path).replace(".py", "")
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)

    abs_dir = os.path.dirname(os.path.abspath(file_path))
    path_inserted = abs_dir not in sys.path
    if path_inserted:
        sys.path.insert(0, abs_dir)

    prev_dry_run = config.dry_run
    prev_disable_caching = config.disable_caching

    try:
        try:
            spec.loader.exec_module(module)
        except Exception as e:
            print(f"ERROR: Failed to load module: {e}")
            return []

        if scene_name:
            if not hasattr(module, scene_name):
                print(f"ERROR: Scene '{scene_name}' not found in {file_path}")
                return []
            scene_class = getattr(module, scene_name)
        else:
            scene_classes = [
                obj for _, obj in module.__dict__.items()
                if isinstance(obj, type)
                and issubclass(obj, Scene)
                and obj is not Scene
                and obj.__module__ == module.__name__
            ]
            if not scene_classes:
                print("ERROR: No Scene class found.")
                return []
            scene_class = scene_classes[0]
            print(f"Auto-detected scene: {scene_class.__name__}")

        # 3D scenes use perspective projection; flat AABB checks would be misleading.
        try:
            if issubclass(scene_class, ThreeDScene):
                print(
                    f"WARNING: {scene_class.__name__} is a ThreeDScene; "
                    "3D bounds checks are not supported. Skipping."
                )
                return []
        except NameError:
            pass

        print(f"\n{'=' * 60}")
        print(f"Inspecting: {scene_class.__name__}")
        print(f"{'=' * 60}\n")

        config.dry_run = True
        config.disable_caching = True

        InspectedClass = _build_inspector_class(scene_class)
        try:
            inspector = InspectedClass()
            inspector.render()
        except Exception as e:
            print(f"ERROR: Scene execution failed: {e}")
            import traceback
            traceback.print_exc()
            return []

        issues = analyze_snapshots(inspector)

        if not issues:
            print("✓ CLEAN: All elements are within bounds, readable, and well-separated.\n")
        else:
            errors = [i for i in issues if i.severity == "ERROR"]
            warnings = [i for i in issues if i.severity == "WARNING"]
            print(f"Found {len(errors)} error(s) and {len(warnings)} warning(s):\n")
            for issue in sorted(issues, key=lambda x: (x.severity != "ERROR", x.frame_time)):
                print(f"  {issue}\n")

        return issues
    finally:
        config.dry_run = prev_dry_run
        config.disable_caching = prev_disable_caching
        if path_inserted and abs_dir in sys.path:
            try:
                sys.path.remove(abs_dir)
            except ValueError:
                pass


def main():
    """CLI entry point."""
    if len(sys.argv) < 2:
        print("Usage: python manim_inspector.py <path_to_script.py> [SceneName]")
        print("\nOptions:")
        print("  path_to_script.py  Path to the Manim scene file")
        print("  SceneName          (Optional) Name of the scene class to inspect")
        sys.exit(1)

    file_path = sys.argv[1]
    scene_name = sys.argv[2] if len(sys.argv) > 2 else None

    if not os.path.exists(file_path):
        print(f"ERROR: File not found: {file_path}")
        sys.exit(1)

    issues = inspect_scene(file_path, scene_name)
    errors = [i for i in issues if i.severity == "ERROR"]
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
