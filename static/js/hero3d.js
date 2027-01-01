/* ============================================================================
   YojanaMitra AI — Interactive Three.js 3D Hero Scene
   Central glowing Citizen Profile node connected to floating Scheme Cards
   and Document Icons. Reacts smoothly to mouse movement.
   Lighter geometry on mobile, reduced-motion aware, WebGL fallback included.
   ============================================================================ */
(function () {
  function showFallback() {
    const fb = document.getElementById('heroFallback');
    const canvas = document.getElementById('hero3d-canvas');
    if (canvas) canvas.style.display = 'none';
    if (fb) fb.classList.add('active');
  }

  function hasWebGL() {
    try {
      const c = document.createElement('canvas');
      return !!(window.WebGLRenderingContext && (c.getContext('webgl') || c.getContext('experimental-webgl')));
    } catch (_) {
      return false;
    }
  }

  function makeCardTexture(title, subtitle, accentHex) {
    const c = document.createElement('canvas');
    c.width = 256;
    c.height = 128;
    const ctx = c.getContext('2d');

    ctx.fillStyle = 'rgba(11, 24, 48, 0.94)';
    ctx.strokeStyle = accentHex;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.roundRect(6, 6, 244, 116, 18);
    ctx.fill();
    ctx.stroke();

    // Accent pill bar
    ctx.fillStyle = accentHex;
    ctx.fillRect(22, 22, 54, 7);

    ctx.fillStyle = '#f8fafc';
    ctx.font = 'bold 26px system-ui, sans-serif';
    ctx.fillText(title, 22, 68);

    ctx.fillStyle = '#cbd5e1';
    ctx.font = '18px system-ui, sans-serif';
    ctx.fillText(subtitle, 22, 98);

    const tex = new THREE.CanvasTexture(c);
    tex.anisotropy = 4;
    return tex;
  }

  document.addEventListener('DOMContentLoaded', () => {
    const canvas = document.getElementById('hero3d-canvas');
    const host = document.getElementById('heroVisual');
    if (!canvas || !host) return;

    const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced || !hasWebGL() || typeof window.THREE === 'undefined') {
      showFallback();
      return;
    }

    const isMobile = window.innerWidth < 768;
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: !isMobile, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? 1.4 : 2));
    renderer.setSize(host.clientWidth, host.clientHeight, false);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, host.clientWidth / host.clientHeight, 0.1, 100);
    camera.position.set(0, 0.2, isMobile ? 11.2 : 9.2);

    const group = new THREE.Group();
    scene.add(group);

    // Lighting (saffron + emerald + white rim)
    scene.add(new THREE.AmbientLight(0xdce8ff, 0.75));
    const saffronLight = new THREE.PointLight(0xff9933, 2.2, 20);
    saffronLight.position.set(-4, 3, 4);
    scene.add(saffronLight);

    const greenLight = new THREE.PointLight(0x22c55e, 1.9, 20);
    greenLight.position.set(4, -2.5, 4);
    scene.add(greenLight);

    // Central Citizen Profile Node
    const coreGeo = new THREE.IcosahedronGeometry(1.05, 1);
    const coreMat = new THREE.MeshStandardMaterial({
      color: 0xff9933,
      emissive: 0x7c2d12,
      emissiveIntensity: 0.6,
      metalness: 0.35,
      roughness: 0.25,
      wireframe: false,
    });
    const citizenNode = new THREE.Mesh(coreGeo, coreMat);
    group.add(citizenNode);

    // Outer Chakra-inspired orbital ring
    const ringGeo = new THREE.TorusGeometry(1.75, 0.032, 12, isMobile ? 42 : 72);
    const ringMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.55 });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.rotation.x = Math.PI / 2.6;
    group.add(ring);

    const ring2 = new THREE.Mesh(
      new THREE.TorusGeometry(2.35, 0.02, 10, isMobile ? 40 : 72),
      new THREE.MeshBasicMaterial({ color: 0x22c55e, transparent: true, opacity: 0.35 })
    );
    ring2.rotation.y = Math.PI / 3;
    ring2.rotation.x = Math.PI / 4;
    group.add(ring2);

    // Floating Scheme Cards
    const schemeDefs = [
      { title: 'PM-KISAN', sub: '₹6,000 / year', color: '#ff9933', pos: [-3.1, 1.55, 0.4] },
      { title: 'Ladki Bahin', sub: '₹1,500 / month', color: '#22c55e', pos: [3.1, 1.45, 0.2] },
      { title: 'MahaDBT EBC', sub: 'Fee Waiver', color: '#38bdf8', pos: [-2.85, -1.6, 0.5] },
      { title: 'PM-JAY 70+', sub: '₹5L Health Cover', color: '#22c55e', pos: [2.9, -1.55, -0.3] },
    ];

    const floaters = [];
    schemeDefs.forEach((sd, i) => {
      const tex = makeCardTexture(sd.title, sd.sub, sd.color);
      const cardMesh = new THREE.Mesh(
        new THREE.PlaneGeometry(2.15, 1.08),
        new THREE.MeshBasicMaterial({ map: tex, transparent: true, side: THREE.DoubleSide })
      );
      cardMesh.position.set(sd.pos[0], sd.pos[1], sd.pos[2]);
      group.add(cardMesh);
      floaters.push({ mesh: cardMesh, base: new THREE.Vector3(...sd.pos), phase: i * 1.4, speed: 0.9 });

      // Glowing connection line from citizen to scheme
      const lineGeo = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(0, 0, 0),
        new THREE.Vector3(...sd.pos),
      ]);
      const line = new THREE.Line(
        lineGeo,
        new THREE.LineBasicMaterial({ color: sd.color, transparent: true, opacity: 0.5 })
      );
      group.add(line);
    });

    // Floating Document Cube Icons (lighter count on mobile)
    const docPositions = isMobile
      ? [[0, 2.75, -0.4], [0.2, -2.65, 0.2]]
      : [[0, 2.75, -0.4], [0.2, -2.65, 0.2], [-3.8, -0.1, -1.0], [3.85, 0.05, -0.9]];
    const docGeo = new THREE.BoxGeometry(0.46, 0.58, 0.14);
    const docMat = new THREE.MeshStandardMaterial({
      color: 0x38bdf8,
      emissive: 0x0c4a6e,
      emissiveIntensity: 0.5,
      metalness: 0.4,
      roughness: 0.3,
    });

    docPositions.forEach((p, idx) => {
      const dMesh = new THREE.Mesh(docGeo, docMat);
      dMesh.position.set(p[0], p[1], p[2]);
      group.add(dMesh);
      floaters.push({ mesh: dMesh, base: new THREE.Vector3(...p), phase: idx * 2.0 + 0.7, speed: 1.2, spin: true });

      const lineGeo = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(0, 0, 0),
        new THREE.Vector3(...p),
      ]);
      group.add(new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.32 })));
    });

    // Ambient star/node particles
    const count = isMobile ? 65 : 150;
    const pArr = new Float32Array(count * 3);
    for (let i = 0; i < count * 3; i += 3) {
      pArr[i] = (Math.random() - 0.5) * 14;
      pArr[i + 1] = (Math.random() - 0.5) * 9;
      pArr[i + 2] = (Math.random() - 0.5) * 8 - 2;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute('position', new THREE.BufferAttribute(pArr, 3));
    const particles = new THREE.Points(
      pGeo,
      new THREE.PointsMaterial({ color: 0xf8fafc, size: 0.045, transparent: true, opacity: 0.42 })
    );
    scene.add(particles);

    // Smooth mouse parallax
    let targetX = 0;
    let targetY = 0;
    const onMove = (x, y) => {
      const rect = host.getBoundingClientRect();
      targetX = ((x - rect.left) / rect.width - 0.5) * 2;
      targetY = ((y - rect.top) / rect.height - 0.5) * 2;
    };
    host.addEventListener('mousemove', (e) => onMove(e.clientX, e.clientY));
    host.addEventListener('mouseleave', () => { targetX = 0; targetY = 0; });
    host.addEventListener('touchmove', (e) => {
      if (e.touches && e.touches[0]) onMove(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: true });

    // Resize handling
    const onResize = () => {
      const w = host.clientWidth || 320;
      const h = host.clientHeight || 300;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
    };
    window.addEventListener('resize', onResize);

    const clock = new THREE.Clock();
    function animate() {
      requestAnimationFrame(animate);
      const t = clock.getElapsedTime();

      citizenNode.rotation.y = t * 0.45;
      citizenNode.rotation.x = Math.sin(t * 0.6) * 0.16;
      ring.rotation.z = t * 0.25;
      ring2.rotation.z = -t * 0.18;

      group.rotation.y += (targetX * 0.34 - group.rotation.y) * 0.05;
      group.rotation.x += (targetY * 0.22 - group.rotation.x) * 0.05;

      floaters.forEach((f) => {
        f.mesh.position.y = f.base.y + Math.sin(t * f.speed + f.phase) * 0.16;
        if (f.spin) {
          f.mesh.rotation.y = t * 0.9 + f.phase;
          f.mesh.rotation.x = Math.sin(t * 0.7 + f.phase) * 0.25;
        } else {
          f.mesh.lookAt(camera.position);
        }
      });

      particles.rotation.y = t * 0.02;
      renderer.render(scene, camera);
    }
    animate();
  });
})();
