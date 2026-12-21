'use client';

import React, { useRef, useEffect, memo } from 'react';
import { useFrame } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import { NeonGlobe } from './NeonGlobe';
import { useAttackStore, Attack } from '@/store/useAttackStore';
import { getContinent } from '@/lib/continentUtils';
import { ParticleStream, useParticleCount } from './ParticleStream';

function latLngToVector3(lat: number, lng: number, radius: number = 1) {
  const phi = (90 - lat) * (Math.PI / 180);
  const theta = (lng + 180) * (Math.PI / 180);
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta)
  );
}

const ATTACK_COLORS: Record<string, THREE.Color> = {
  udp_flood: new THREE.Color('#F4A261'),
  syn_flood: new THREE.Color('#E6864A'),
  http_flood: new THREE.Color('#E63946'),
  unknown: new THREE.Color('#4A9EFF'),
};

const ATTACK_HEX: Record<string, string> = {
  udp_flood: '#F4A261',
  syn_flood: '#E6864A',
  http_flood: '#E63946',
  unknown: '#4A9EFF',
};

const LIFETIME = 3.5;
const FADE_IN_END = 0.15;
const PARTICLE_START = 0.1;
const PARTICLE_END = 1.2;
const IMPACT_TIME = 1.2;
const FADE_OUT_START = 2.5;

interface ImperativeArc {
  id: string;
  group: THREE.Group;
  line: THREE.Line;
  sourceDot: THREE.Mesh;
  targetDot: THREE.Mesh;
  particle: THREE.Mesh;
  ring: THREE.Mesh;
  ring2: THREE.Mesh;
  ring3: THREE.Mesh;
  impactLight: THREE.PointLight;
  curve: THREE.QuadraticBezierCurve3;
  targetQuaternion: THREE.Quaternion;
  confidence: number;
  life: number;
  volume: number;
  continent: string;
  attackType: string;
  sourceCountry: string;
  color: THREE.Color;
  particleCount: number;
}

function createArcMesh(attack: Attack): ImperativeArc {
  const group = new THREE.Group();
  group.renderOrder = 4;

  const sourceRadius = 1 + Math.random() * 0.002;
  const targetRadius = 1 + Math.random() * 0.002;
  const sourceVec = latLngToVector3(attack.source.lat, attack.source.lng, sourceRadius);
  const targetVec = latLngToVector3(attack.target.lat, attack.target.lng, targetRadius);

  const mid = new THREE.Vector3().addVectors(sourceVec, targetVec).multiplyScalar(0.5);
  const distance = sourceVec.distanceTo(targetVec);
  const elevation = 1 + 0.2 + distance * 0.6;
  mid.normalize().multiplyScalar(elevation);

  const curve = new THREE.QuadraticBezierCurve3(sourceVec, mid, targetVec);
  const points = curve.getPoints(60);
  const color = ATTACK_COLORS[attack.type] || ATTACK_COLORS.unknown;
  const hex = ATTACK_HEX[attack.type] || '#4A9EFF';
  const volume = attack.volume || 10000;
  const baseOpacity = Math.min(volume / 50000, 1.0);

  // Tapered beam with vertex colors
  const positions = new Float32Array(points.length * 3);
  const colors = new Float32Array(points.length * 3);
  points.forEach((p, i) => {
    positions[i * 3] = p.x;
    positions[i * 3 + 1] = p.y;
    positions[i * 3 + 2] = p.z;
    const t = i / (points.length - 1);
    // Tapered opacity: thick at source, thin at target
    const taper = 1.0 - t * 0.6;
    const opacity = (0.3 + t * 0.7) * baseOpacity * taper;
    colors[i * 3] = color.r * opacity;
    colors[i * 3 + 1] = color.g * opacity;
    colors[i * 3 + 2] = color.b * opacity;
  });

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));

  const lineMaterial = new THREE.LineBasicMaterial({
    vertexColors: true,
    transparent: true,
    opacity: attack.confidence * 0.6,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const line = new THREE.Line(geometry, lineMaterial);
  group.add(line);

  // Source dot with glow
  const sourceDotMat = new THREE.MeshBasicMaterial({
    color: '#60A5FA',
    transparent: true,
    opacity: 0.9,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const sourceDot = new THREE.Mesh(new THREE.SphereGeometry(0.008, 12, 12), sourceDotMat);
  sourceDot.position.copy(sourceVec);
  group.add(sourceDot);

  // Target dot with glow
  const targetDotMat = new THREE.MeshBasicMaterial({
    color: hex,
    transparent: true,
    opacity: 1.0,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const targetDot = new THREE.Mesh(new THREE.SphereGeometry(0.012, 12, 12), targetDotMat);
  targetDot.position.copy(targetVec);
  group.add(targetDot);

  // Single traveling particle
  const particleMat = new THREE.MeshBasicMaterial({
    color: '#FFFFFF',
    transparent: true,
    opacity: 1,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const particle = new THREE.Mesh(new THREE.SphereGeometry(0.006, 8, 8), particleMat);
  particle.position.copy(sourceVec);
  particle.visible = false;
  group.add(particle);

  // Impact rings (3 rings for staggered shockwave)
  const createRing = (innerR: number, outerR: number, opacity: number) => {
    const mat = new THREE.MeshBasicMaterial({
      color: hex,
      transparent: true,
      opacity,
      side: THREE.DoubleSide,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    const ring = new THREE.Mesh(new THREE.RingGeometry(innerR, outerR, 48), mat);
    ring.position.copy(targetVec);
    ring.visible = false;
    return ring;
  };

  const ring = createRing(0.012, 0.016, 0.6);
  const ring2 = createRing(0.02, 0.024, 0.3);
  const ring3 = createRing(0.032, 0.036, 0.15);
  group.add(ring);
  group.add(ring2);
  group.add(ring3);

  // Impact light for flash effect
  const impactLight = new THREE.PointLight(color, 0, 0.4);
  impactLight.position.copy(targetVec);
  group.add(impactLight);

  // Quaternion for ring alignment to globe surface
  const normal = targetVec.clone().normalize();
  const targetQuaternion = new THREE.Quaternion();
  targetQuaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), normal);

  // Calculate particle count based on volume
  const particleCount = volume > 50000 ? 60 : volume > 30000 ? 45 : volume > 10000 ? 30 : 15;

  return {
    id: attack.id,
    group, line, sourceDot, targetDot, particle, ring, ring2, ring3, impactLight,
    curve, targetQuaternion, confidence: attack.confidence, life: 0, volume,
    continent: getContinent(attack.source?.country || '??'),
    attackType: attack.type,
    sourceCountry: attack.source?.country || '??',
    color: color.clone(),
    particleCount,
  };
}

const StaticEnvironment = memo(() => (
  <>
    <ambientLight intensity={0.35} />
    <directionalLight position={[5, 3, 5]} intensity={0.7} color="#ffffff" />
    <pointLight position={[-5, -3, -5]} intensity={0.25} color="#94A3B8" />
    <NeonGlobe />
  </>
));
StaticEnvironment.displayName = 'StaticEnvironment';

export function Scene() {
  const controlsRef = useRef<any>(null);
  const arcsRef = useRef<Map<string, ImperativeArc>>(new Map());
  const sceneRef = useRef<THREE.Object3D | null>(null);
  const pendingRemoveRef = useRef<Set<string>>(new Set());
  const wasFocusedRef = useRef(false);
  const raycasterRef = useRef(new THREE.Raycaster());
  const pointerRef = useRef(new THREE.Vector2());
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);

  useFrame((state, delta) => {
    if (!controlsRef.current) return;

    const { scene, camera } = state;
    if (!sceneRef.current) sceneRef.current = scene;
    if (!cameraRef.current) cameraRef.current = camera as THREE.PerspectiveCamera;

    const store = useAttackStore.getState();
    const { selectedAttackId, focusLatLng, filteredContinent, filteredAttackType, filteredSourceCountry, squelchLowConfidence } = store;
    const dimmed = selectedAttackId !== null;

    arcsRef.current.forEach((arc) => {
      // Squelch filter: hide low-confidence arcs if squelch is active
      if (squelchLowConfidence && arc.confidence < 0.5 && arc.life > FADE_IN_END) {
        arc.group.visible = false;
        return;
      }

      // Attack type filter: dim arcs that don't match the selected type
      const typeMatch = !filteredAttackType || arc.attackType === filteredAttackType;

      // Source country filter: dim arcs that don't match the selected source
      const sourceMatch = !filteredSourceCountry || arc.sourceCountry === filteredSourceCountry;

      arc.life += delta;

      let opacity = arc.confidence;
      if (arc.life < FADE_IN_END) {
        opacity = (arc.life / FADE_IN_END) * arc.confidence;
      } else if (arc.life < FADE_OUT_START) {
        const pulse = Math.sin(state.clock.elapsedTime * 8) * 0.12 + 0.88;
        opacity = arc.confidence * pulse;
      } else if (arc.life < LIFETIME) {
        opacity = arc.confidence * (1 - (arc.life - FADE_OUT_START) / (LIFETIME - FADE_OUT_START));
      } else {
        arc.group.visible = false;
        pendingRemoveRef.current.add(arc.id);
        return;
      }

      const isSelected = selectedAttackId === arc.id;
      const continentMatch = !filteredContinent || arc.continent === filteredContinent;
      
      // Compute dim factor with all filters
      let dimFactor = 1.0;
      if (dimmed && !isSelected) dimFactor = 0.12;
      if (!continentMatch) dimFactor = 0.12;
      if (!typeMatch) dimFactor = Math.min(dimFactor, 0.15);
      if (!sourceMatch) dimFactor = Math.min(dimFactor, 0.15);
      
      const effectiveOpacity = opacity * dimFactor;

      // Animate line (tapered beam)
      const lineMat = arc.line.material as THREE.LineBasicMaterial;
      if (Math.abs(lineMat.opacity - effectiveOpacity) > 0.01) {
        lineMat.opacity = THREE.MathUtils.lerp(lineMat.opacity, effectiveOpacity * 0.6, 0.1);
      }

      // Animate source dot
      const srcMat = arc.sourceDot.material as THREE.MeshBasicMaterial;
      const srcTarget = effectiveOpacity * 0.9;
      if (Math.abs(srcMat.opacity - srcTarget) > 0.01) {
        srcMat.opacity = THREE.MathUtils.lerp(srcMat.opacity, srcTarget, 0.1);
      }

      // Animate target dot
      const tgtMat = arc.targetDot.material as THREE.MeshBasicMaterial;
      const tgtTarget = effectiveOpacity;
      if (Math.abs(tgtMat.opacity - tgtTarget) > 0.01) {
        tgtMat.opacity = THREE.MathUtils.lerp(tgtMat.opacity, tgtTarget, 0.1);
      }

      // Animate traveling particle
      if (arc.life > PARTICLE_START && arc.life < PARTICLE_END) {
        const t = (arc.life - PARTICLE_START) / (PARTICLE_END - PARTICLE_START);
        const point = arc.curve.getPoint(t);
        arc.particle.position.copy(point);
        arc.particle.visible = true;
        const particleMat = arc.particle.material as THREE.MeshBasicMaterial;
        particleMat.opacity = Math.min(1, t * 2) * dimFactor;
        // Pulse effect on particle
        const particleScale = 0.8 + Math.sin(state.clock.elapsedTime * 12) * 0.2;
        arc.particle.scale.setScalar(particleScale);
      } else {
        arc.particle.visible = false;
      }

      // Animate impact shockwaves (3 rings)
      if (arc.life > IMPACT_TIME) {
        const ringAge = arc.life - IMPACT_TIME;
        const progress = Math.min(ringAge / 2.0, 1.0);
        const volumeScale = Math.min(arc.volume / 15000, 5);

        // Ring 1 - primary shockwave
        arc.ring.visible = true;
        arc.ring.quaternion.copy(arc.targetQuaternion);
        const scale1 = 1 + progress * 8 * volumeScale * 0.3;
        arc.ring.scale.setScalar(Math.min(scale1, 12));
        const ringMat = arc.ring.material as THREE.MeshBasicMaterial;
        ringMat.opacity = Math.max(0, 0.6 * Math.exp(-progress * 3)) * dimFactor;

        // Ring 2 - secondary shockwave (delayed)
        if (progress > 0.1) {
          arc.ring2.visible = true;
          arc.ring2.quaternion.copy(arc.targetQuaternion);
          const subProgress2 = (progress - 0.1) / 0.9;
          const scale2 = 1 + subProgress2 * 6 * volumeScale * 0.3;
          arc.ring2.scale.setScalar(Math.min(scale2, 10));
          const ring2Mat = arc.ring2.material as THREE.MeshBasicMaterial;
          ring2Mat.opacity = Math.max(0, 0.3 * Math.exp(-subProgress2 * 3)) * dimFactor;
        } else {
          arc.ring2.visible = false;
        }

        // Ring 3 - tertiary shockwave (more delayed)
        if (progress > 0.2) {
          arc.ring3.visible = true;
          arc.ring3.quaternion.copy(arc.targetQuaternion);
          const subProgress3 = (progress - 0.2) / 0.8;
          const scale3 = 1 + subProgress3 * 5 * volumeScale * 0.3;
          arc.ring3.scale.setScalar(Math.min(scale3, 8));
          const ring3Mat = arc.ring3.material as THREE.MeshBasicMaterial;
          ring3Mat.opacity = Math.max(0, 0.15 * Math.exp(-subProgress3 * 4)) * dimFactor;
        } else {
          arc.ring3.visible = false;
        }

        // Impact flash
        if (ringAge < 0.15) {
          arc.impactLight.intensity = 2.5 * (1 - ringAge / 0.15) * dimFactor;
        } else {
          arc.impactLight.intensity = 0;
        }
      } else {
        arc.ring.visible = false;
        arc.ring2.visible = false;
        arc.ring3.visible = false;
        arc.impactLight.intensity = 0;
      }
    });

    const isFocused = !!(focusLatLng && focusLatLng.lat !== undefined && focusLatLng.lng !== undefined);

    if (isFocused) {
      if (!wasFocusedRef.current) {
        controlsRef.current.enabled = false;
        wasFocusedRef.current = true;
      }
      const targetVec = latLngToVector3(focusLatLng.lat, focusLatLng.lng, 1);
      controlsRef.current.target.lerp(targetVec, 0.05);
      const idealPos = targetVec.clone().multiplyScalar(2.2);
      camera.position.lerp(idealPos, 0.03);
    } else {
      if (wasFocusedRef.current) {
        controlsRef.current.enabled = true;
        controlsRef.current.autoRotate = true;
        wasFocusedRef.current = false;
      }
    }
  });

  useEffect(() => {
    const processQueues = setInterval(() => {
      const currentScene = sceneRef.current;
      if (!currentScene) return;

      const expiredIds = new Set(pendingRemoveRef.current);
      pendingRemoveRef.current.clear();

      expiredIds.forEach((id) => {
        const arc = arcsRef.current.get(id);
        if (arc) {
          currentScene.remove(arc.group);
          arcsRef.current.delete(id);
        }
      });

      const { attacks } = useAttackStore.getState();
      if (!attacks || !Array.isArray(attacks)) return;

      const currentIds = new Set<string>();
      attacks.slice(-30).forEach((attack) => {
        if (!attack || !attack.id) return;
        currentIds.add(attack.id);

        if (!arcsRef.current.has(attack.id)) {
          const arc = createArcMesh(attack);
          currentScene.add(arc.group);
          arcsRef.current.set(attack.id, arc);
        }
      });

      arcsRef.current.forEach((arc, id) => {
        if (!currentIds.has(id)) {
          currentScene.remove(arc.group);
          arcsRef.current.delete(id);
        }
      });
    }, 500);

    return () => {
      clearInterval(processQueues);
      const currentScene = sceneRef.current;
      if (currentScene) {
        arcsRef.current.forEach((arc) => {
          currentScene.remove(arc.group);
        });
        arcsRef.current.clear();
      }
    };
  }, []);

  useEffect(() => {
    const canvas = document.querySelector('canvas');
    if (!canvas) return;

    const onPointerDown = (event: PointerEvent) => {
      const cam = cameraRef.current;
      if (!cam) return;

      const rect = canvas.getBoundingClientRect();
      pointerRef.current.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      pointerRef.current.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

      raycasterRef.current.setFromCamera(pointerRef.current, cam);

      const targets: THREE.Mesh[] = [];
      arcsRef.current.forEach((arc) => {
        if (arc.targetDot.visible) targets.push(arc.targetDot);
      });

      const intersects = raycasterRef.current.intersectObjects(targets, false);
      if (intersects.length > 0) {
        const hitMesh = intersects[0].object as THREE.Mesh;
        const entries = Array.from(arcsRef.current.entries());
        for (const [id, arc] of entries) {
          if (arc.targetDot === hitMesh) {
            useAttackStore.getState().selectAttack(id);
            break;
          }
        }
      }
    };

    canvas.addEventListener('pointerdown', onPointerDown);
    return () => canvas.removeEventListener('pointerdown', onPointerDown);
  }, []);

  return (
    <>
      <StaticEnvironment />

      <OrbitControls
        ref={controlsRef}
        enableZoom
        enablePan
        autoRotate
        autoRotateSpeed={0.2}
        minDistance={1.5}
        maxDistance={5}
      />
    </>
  );
}
