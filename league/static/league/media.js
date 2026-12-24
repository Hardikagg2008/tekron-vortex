// Optional decorative video. Static scenery remains visible until playback starts.
export function setupVideo(onPlaybackChange) {
  const video = document.querySelector('.cinema-video');
  if (!video) return {pause(){},resume(){},dispose(){}};
  const hero = video.closest('.cinema-hero');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let visible = true, failed = false, loaded = false, paused = false, disposed = false;
  const active = value => {
    hero.classList.toggle('video-active', value);
    onPlaybackChange(value);
  };
  const stop = () => { video.pause(); active(false); };
  const play = () => {
    if (disposed || paused || reduced.matches || document.hidden || !visible || failed) { stop(); return; }
    if (!loaded) {
      loaded = true;
      video.querySelectorAll('source[data-src]').forEach(source => { source.src = source.dataset.src; });
      video.muted = true;
      video.load();
    }
    video.play().catch(() => { active(false); });
  };
  const playing = () => {
    if (paused || document.hidden || reduced.matches || !visible) stop();
    else active(true);
  };
  const error = () => { failed = true; stop(); };
  const sources = [...video.querySelectorAll('source')];
  let failures = 0;
  const sourceError = () => { if (++failures >= sources.length) error(); };
  const observer = new IntersectionObserver(entries => {
    visible = entries[0].isIntersecting; if (visible) play(); else stop();
  });
  observer.observe(hero);
  video.addEventListener('playing', playing);
  video.addEventListener('error', error);
  sources.forEach(source => source.addEventListener('error', sourceError));
  document.addEventListener('visibilitychange', play);
  reduced.addEventListener('change', play);
  return {
    pause(){ paused = true; stop(); },
    resume(){ paused = false; play(); },
    dispose(){
      disposed = true; observer.disconnect(); video.pause();
      video.removeEventListener('playing', playing); video.removeEventListener('error', error);
      sources.forEach(source => source.removeEventListener('error', sourceError));
      document.removeEventListener('visibilitychange', play); reduced.removeEventListener('change', play);
    }
  };
}
