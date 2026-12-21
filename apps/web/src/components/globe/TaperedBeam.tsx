'use client';

import { useMemo } from 'react';
import * as THREE from 'three';

interface TaperedBeamMaterialProps {
  color: THREE.Color;
  opacity?: number;
  pulseSpeed?: number;
  taperStart?: number;
  taperEnd?: number;
}

// Vertex Shader
const vertexShader = `
  varying vec2 vUv;
  varying float vProgress;
  varying vec3 vWorldPosition;

  void main() {
    vUv = uv;

    // Use the Y coordinate of the line geometry to determine progress
    // Lines go from source (index 0) to target (last index)
    vProgress = uv.y;

    vec4 worldPos = modelMatrix * vec4(position, 1.0);
    vWorldPosition = worldPos.xyz;

    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`;

// Fragment Shader
const fragmentShader = `
  uniform vec3 uColor;
  uniform float uOpacity;
  uniform float uTime;
  uniform float uPulseSpeed;
  uniform float uTaperStart;
  uniform float uTaperEnd;

  varying vec2 vUv;
  varying float vProgress;
  varying vec3 vWorldPosition;

  void main() {
    // Taper: thick at source, thin at target
    float taper = mix(uTaperStart, uTaperEnd, vProgress);

    // Pulse effect for energy feel
    float pulse = sin(uTime * uPulseSpeed + vProgress * 6.28) * 0.12 + 0.88;

    // Edge fade (thinner at edges of the line)
    float edgeFade = 1.0 - smoothstep(0.3, 1.0, abs(vUv.x - 0.5) * 2.0);

    // Core glow (brighter in center)
    float coreGlow = 1.0 - smoothstep(0.0, 0.5, abs(vUv.x - 0.5) * 2.0);

    // Combine for final opacity
    float alpha = uOpacity * taper * pulse * edgeFade;

    // Add core glow for energy effect
    vec3 finalColor = uColor + uColor * coreGlow * 0.3;

    gl_FragColor = vec4(finalColor, alpha);
  }
`;

export function useTaperedBeamMaterial({
  color,
  opacity = 0.7,
  pulseSpeed = 4.0,
  taperStart = 1.0,
  taperEnd = 0.3,
}: TaperedBeamMaterialProps): THREE.ShaderMaterial {
  const material = useMemo(() => {
    return new THREE.ShaderMaterial({
      uniforms: {
        uColor: { value: color },
        uOpacity: { value: opacity },
        uTime: { value: 0 },
        uPulseSpeed: { value: pulseSpeed },
        uTaperStart: { value: taperStart },
        uTaperEnd: { value: taperEnd },
      },
      vertexShader,
      fragmentShader,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
    });
  }, [color.r, color.g, color.b, opacity, pulseSpeed, taperStart, taperEnd]);

  return material;
}

// Helper to create tapered beam line geometry from a curve
export function createTaperedBeamGeometry(
  curve: THREE.QuadraticBezierCurve3,
  segments: number = 50
): THREE.BufferGeometry {
  const points = curve.getPoints(segments);

  // Create a ribbon-like geometry (extruded line)
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  const thickness = 0.001; // Base thickness of the beam

  points.forEach((point, i) => {
    const t = i / (points.length - 1);

    // Get direction along curve
    const tangent = curve.getTangent(t);

    // Create perpendicular vector (simplified - just offset in Y)
    const perpendicular = new THREE.Vector3(0, 1, 0);

    // Offset points on either side of the curve
    const offset = perpendicular.clone().multiplyScalar(thickness);

    const p1 = point.clone().add(offset);
    const p2 = point.clone().sub(offset);

    positions.push(p1.x, p1.y, p1.z);
    positions.push(p2.x, p2.y, p2.z);

    // UVs: x = side (0 or 1), y = progress along curve
    uvs.push(0, t);
    uvs.push(1, t);

    // Create triangles (except for last pair)
    if (i < points.length - 1) {
      const base = i * 2;
      indices.push(base, base + 1, base + 2);
      indices.push(base + 1, base + 3, base + 2);
    }
  });

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);

  return geometry;
}
