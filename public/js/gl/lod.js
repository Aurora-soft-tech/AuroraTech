// Lighter geometry for things seen from far away or drawn many times.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

/**
 * A turned (round) object rebuilt as a simple lathe shape with the same outline.
 * A Blender spool is 9,000 triangles; a hundred of them on a distant shelf look the same at 500.
 */
export function latheOf(geometry, radial = 16, tolerance = 0.012) {
  const pos = geometry.attributes.position;
  const widest = new Map();                      // height → largest radius at that height
  for (let i = 0; i < pos.count; i++) {
    const y = Math.round(pos.getY(i) * 100) / 100;
    const r = Math.hypot(pos.getX(i), pos.getZ(i));
    if (r > (widest.get(y) ?? 0)) widest.set(y, r);
  }
  const outline = [...widest].sort((a, b) => a[0] - b[0]).map(([y, r]) => new THREE.Vector2(r, y));
  // drop points that barely change the outline (Douglas–Peucker)
  const keep = (a, b) => {
    let worst = 0, at = -1;
    const A = outline[a], B = outline[b], len = A.distanceTo(B) || 1;
    for (let i = a + 1; i < b; i++) {
      const p = outline[i];
      const d = Math.abs((B.x - A.x) * (A.y - p.y) - (A.x - p.x) * (B.y - A.y)) / len;
      if (d > worst) { worst = d; at = i; }
    }
    return worst > tolerance ? [...keep(a, at), ...keep(at, b).slice(1)] : [A, B];
  };
  const line = keep(0, outline.length - 1);
  return new THREE.LatheGeometry([new THREE.Vector2(0, line[0].y), ...line, new THREE.Vector2(0, line[line.length - 1].y)], radial);
}

/** Several still meshes that share a material → one mesh (one draw call instead of many). */
export function fuse(meshes) {
  const geos = meshes.map((m) => { m.updateMatrix(); return m.geometry.clone().applyMatrix4(m.matrix); });
  const mesh = new THREE.Mesh(mergeGeometries(geos), meshes[0].material);
  geos.forEach((g) => g.dispose());
  return mesh;
}
