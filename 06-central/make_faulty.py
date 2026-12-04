"""SOLO PARA LA DEMO: copia un paquete con umbral 0.99 (casi nunca rechaza) para provocar el rollback."""
import json
import shutil
from pathlib import Path

root = Path(__file__).parent / "models"
dest = root / "9.9.9"
shutil.copytree(root / "2.0.0", dest, dirs_exist_ok=True)
(dest / "metrics.json").unlink(missing_ok=True)
cfg = json.loads((dest / "model.json").read_text())
cfg.update(version="9.9.9", model="defectuoso-demo", threshold=0.99)
(dest / "model.json").write_text(json.dumps(cfg, indent=2))
print("Creado", dest)
