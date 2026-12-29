class WeatherParticleField {
  mount() {
    if (!window.p5 || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    document.querySelectorAll('[data-weather-particles]').forEach(host => {
      if (host.dataset.weatherParticlesReady) return;
      host.dataset.weatherParticlesReady = 'true';

      const instance = new window.p5(p => {
        let motes = [];

        p.setup = () => {
          const bounds = host.getBoundingClientRect();
          p.createCanvas(Math.max(1, bounds.width), Math.max(1, bounds.height));
          p.noStroke();
          motes = Array.from({ length: 18 }, () => ({
            x: p.random(bounds.width),
            y: p.random(bounds.height),
            radius: p.random(1, 2.4),
            speed: p.random(.08, .3),
            alpha: p.random(18, 58),
            drift: p.random(-.12, .12),
          }));
        };

        p.draw = () => {
          p.clear();
          motes.forEach(mote => {
            mote.y -= mote.speed;
            mote.x += mote.drift + Math.sin((p.frameCount + mote.y) * .012) * .08;
            if (mote.y < -3) {
              mote.y = p.height + 3;
              mote.x = p.random(p.width);
            }
            p.fill(224, 245, 255, mote.alpha);
            p.circle(mote.x, mote.y, mote.radius * 2);
          });
        };
      }, host);

      new ResizeObserver(() => {
        const bounds = host.getBoundingClientRect();
        instance.resizeCanvas(Math.max(1, bounds.width), Math.max(1, bounds.height));
      }).observe(host);
    });
  }
}

const weatherParticleField = new WeatherParticleField();
document.addEventListener('DOMContentLoaded', () => weatherParticleField.mount());
document.body.addEventListener('htmx:afterSwap', () => weatherParticleField.mount());