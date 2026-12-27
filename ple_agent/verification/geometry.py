"""Geometry verification: CAD/IFC/DXF geometry checks.

Validates exported geometry files, checks spatial intersections/clashes,
and verifies coordinates and dimensions against source drawings.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class GeometryCheck:
    check_id: str
    description: str
    file_path: str
    status: str  # "Pass" / "Fail" / "Unverified"
    detail: str = ""


class GeometryVerifier:
    """Validates geometry files and spatial relationships."""

    def __init__(self):
        self.checks: list[GeometryCheck] = []

    def validate_file_exists_and_nonempty(self, path: str, check_id: str) -> GeometryCheck:
        p = Path(path)
        exists = p.exists()
        nonempty = exists and p.stat().st_size > 0
        status = "Pass" if nonempty else ("Unverified" if exists else "Fail")
        detail = f"size={p.stat().st_size} bytes" if nonempty else ("empty file" if exists else "file not found")
        check = GeometryCheck(check_id=check_id, description="Geometry file exists and is non-empty",
                              file_path=path, status=status, detail=detail)
        self.checks.append(check)
        return check

    def validate_ifc(self, path: str, check_id: str) -> GeometryCheck:
        """Validate an IFC4 file if ifcopenshell is available."""
        try:
            import ifcopenshell  # type: ignore
            model = ifcopenshell.open(path)
            entities = model.by_type("IfcBuilding")
            status = "Pass" if entities else "Fail"
            detail = f"opened OK, {len(entities)} IfcBuilding entity(ies)"
        except ImportError:
            status = "Unverified"
            detail = "ifcopenshell not installed; skipped"
        except Exception as exc:  # noqa: BLE001
            status = "Fail"
            detail = f"open failed: {exc}"
        check = GeometryCheck(check_id=check_id, description="IFC4 file validation",
                              file_path=path, status=status, detail=detail)
        self.checks.append(check)
        return check

    def validate_dxf(self, path: str, check_id: str) -> GeometryCheck:
        """Validate a DXF file if ezdxf is available."""
        try:
            import ezdxf  # type: ignore
            doc = ezdxf.readfile(path)
            msp = doc.modelspace()
            n_entities = len(list(msp))
            status = "Pass" if n_entities > 0 else "Fail"
            detail = f"opened OK, {n_entities} entities in modelspace"
        except ImportError:
            status = "Unverified"
            detail = "ezdxf not installed; skipped"
        except Exception as exc:  # noqa: BLE001
            status = "Fail"
            detail = f"read failed: {exc}"
        check = GeometryCheck(check_id=check_id, description="DXF file validation",
                              file_path=path, status=status, detail=detail)
        return check

    def clash_check(
        self, check_id: str, object_a: dict[str, Any], object_b: dict[str, Any],
        clearance_required: float,
    ) -> GeometryCheck:
        """Simple bounding-box clash check between two objects.

        Objects have keys: min_x, max_x, min_y, max_y, min_z, max_z (in same units).
        Returns Fail if they intersect with less than required clearance.
        """
        def separated(a, b, axis: str, clearance: float) -> bool:
            return (a[f"max_{axis}"] + clearance <= b[f"min_{axis}"]
                    or b[f"max_{axis}"] + clearance <= a[f"min_{axis}"])

        axes = ("x", "y", "z")
        # No clash if separated on ANY axis; clash only if overlapping on all axes.
        clear = any(separated(object_a, object_b, ax, clearance_required) for ax in axes)
        status = "Pass" if clear else "Fail"
        detail = "no clash" if clear else f"clash detected (required clearance {clearance_required})"
        check = GeometryCheck(check_id=check_id, description="MEP/structural clash check",
                              file_path="", status=status, detail=detail)
        self.checks.append(check)
        return check

    def summary(self) -> dict[str, Any]:
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c.status == "Pass")
        failed = sum(1 for c in self.checks if c.status == "Fail")
        unverified = sum(1 for c in self.checks if c.status == "Unverified")
        return {
            "total": total,
            "passed": passed,
            "failed": failed,
            "unverified": unverified,
            "pass_rate": round(passed / total, 4) if total else 1.0,
        }

    # ------------------------------------------------------------------ #
    # Task 15: Additional CAD/BIM inspection helpers
    # ------------------------------------------------------------------ #

    def validate_step(self, path: str, check_id: str) -> GeometryCheck:
        """Validate a STEP file if a reader is available."""
        try:
            import cadquery as cq  # type: ignore
            shape = cq.importers.importStep(path)
            status = "Pass"
            detail = "STEP file imported successfully"
        except ImportError:
            # Fall back to basic text check
            try:
                with open(path) as f:
                    head = f.read(256)
                if "ISO-10303-21" in head:
                    status = "Pass"
                    detail = "STEP header found (cadquery not installed; basic check only)"
                else:
                    status = "Fail"
                    detail = "STEP header not found"
            except Exception as exc:
                status = "Fail"
                detail = f"read failed: {exc}"
        except Exception as exc:
            status = "Fail"
            detail = f"import failed: {exc}"
        check = GeometryCheck(
            check_id=check_id, description="STEP file validation",
            file_path=path, status=status, detail=detail,
        )
        self.checks.append(check)
        return check

    def validate_drawing_dimensions(
        self, check_id: str, extracted_dims: list[float],
        source_dims: list[float], tolerance_pct: float = 1.0,
    ) -> GeometryCheck:
        """Compare extracted drawing dimensions against source dimensions."""
        if len(extracted_dims) != len(source_dims):
            status = "Fail"
            detail = f"dimension count mismatch: {len(extracted_dims)} vs {len(source_dims)}"
        else:
            mismatches = 0
            for e, s in zip(extracted_dims, source_dims):
                if abs(e - s) > abs(s) * tolerance_pct / 100.0:
                    mismatches += 1
            status = "Pass" if mismatches == 0 else "Fail"
            detail = f"{mismatches} of {len(source_dims)} dimensions outside {tolerance_pct}% tolerance"
        check = GeometryCheck(
            check_id=check_id, description="Drawing dimension verification",
            file_path="", status=status, detail=detail,
        )
        self.checks.append(check)
        return check

    def equipment_clearance_check(
        self, check_id: str, equipment_a: dict[str, Any],
        equipment_b: dict[str, Any], min_clearance: float,
    ) -> GeometryCheck:
        """Check minimum clearance between two equipment items (MEP coordination)."""
        # Simple center-to-center distance check
        import math
        dx = equipment_a.get("x", 0) - equipment_b.get("x", 0)
        dy = equipment_a.get("y", 0) - equipment_b.get("y", 0)
        dz = equipment_a.get("z", 0) - equipment_b.get("z", 0)
        distance = math.sqrt(dx * dx + dy * dy + dz * dz)
        radius_a = equipment_a.get("radius", 0)
        radius_b = equipment_b.get("radius", 0)
        required = radius_a + radius_b + min_clearance
        status = "Pass" if distance >= required else "Fail"
        detail = f"distance={distance:.2f}, required={required:.2f}"
        check = GeometryCheck(
            check_id=check_id, description="Equipment clearance check",
            file_path="", status=status, detail=detail,
        )
        self.checks.append(check)
        return check
