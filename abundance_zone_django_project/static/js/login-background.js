class LoginAmbientField {
  constructor() {
    this.media = window.matchMedia('(prefers-color-scheme: dark)');
  }

  start() {
    const host = document.getElementById('login-ambient') || document.getElementById('admin-ambient');
    const shell = document.querySelector('[data-login-shell]') || document.querySelector('[data-admin-shell]');
    if (!host) return;

    const syncTheme = () => {
      const theme = document.documentElement.dataset.azTheme || (this.media.matches ? 'dark' : 'light');
      if (shell) shell.dataset.systemTheme = theme;
      document.querySelector('meta[name="color-scheme"]')?.setAttribute('content', theme);
    };
    syncTheme();
    document.addEventListener('az:theme-change', syncTheme);
    this.media.addEventListener('change', () => {
      if (document.documentElement.dataset.azTheme === 'system') syncTheme();
    });

    if (!window.p5 || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    const field = new window.p5(p => {
      let stars = [];
      const colors = [[139, 92, 246], [16, 185, 129], [56, 189, 248]];

      const resize = () => {
        p.resizeCanvas(window.innerWidth, window.innerHeight);
        const target = Math.min(220, Math.max(90, Math.floor((p.width * p.height) / 6500)));
        stars = Array.from({ length: target }, () => ({
          x: p.random(p.width),
          y: p.random(p.height),
          size: p.random(2, 6),
          phase: p.random(p.TWO_PI),
          speed: p.random(.006, .02),
          drift: p.random(-.08, .08),
          color: colors[Math.floor(p.random(colors.length))],
        }));
      };

      p.setup = () => {
        const renderer = p.createCanvas(window.innerWidth, window.innerHeight);
        renderer.parent(host);
        p.pixelDensity(1);
        resize();
        new ResizeObserver(resize).observe(host);
      };

      p.draw = () => {
        p.clear();
        const dark = document.documentElement.dataset.azTheme === 'dark';
        stars.forEach(star => {
          star.phase += star.speed;
          star.y -= .035;
          star.x += star.drift;
          if (star.y < -8) star.y = p.height + 8;
          const alpha = (dark ? 85 : 46) + (Math.sin(star.phase) + 1) * (dark ? 72 : 54);
          p.push();
          p.translate(star.x, star.y);
          p.rotate(star.phase * .25);
          p.noStroke();
          p.fill(...star.color, alpha);
          p.beginShape();
          for (let point = 0; point < 8; point += 1) {
            const angle = point * p.TWO_PI / 8;
            const radius = point % 2 === 0 ? star.size : star.size * .22;
            p.vertex(Math.cos(angle) * radius, Math.sin(angle) * radius);
          }
          p.endShape(p.CLOSE);
          p.pop();
        });

        p.push();
        p.translate(p.width * .78, p.height * .25);
        p.rotate(p.frameCount * .0035);
        p.noFill();
        p.stroke(dark ? 139 : 139, dark ? 112 : 92, dark ? 246 : 246, dark ? 28 : 20);
        p.strokeWeight(1);
        p.ellipse(0, 0, Math.min(p.width * .48, 620), Math.min(p.height * .48, 460));
        p.noStroke();
        for (let orbit = 0; orbit < 3; orbit += 1) {
          const angle = p.frameCount * .012 + orbit * p.TWO_PI / 3;
          const x = Math.cos(angle) * Math.min(p.width * .24, 310);
          const y = Math.sin(angle) * Math.min(p.height * .24, 230);
          p.fill(...colors[orbit], dark ? 120 : 80);
          p.ellipse(x, y, orbit === 0 ? 8 : 5, orbit === 0 ? 8 : 5);
        }
        p.pop();
      };

      p.windowResized = resize;
    }, host);

    window.addEventListener('beforeunload', () => field.remove(), { once: true });
  }
}

document.addEventListener('DOMContentLoaded', () => new LoginAmbientField().start());