// Keeps playing after the popup closes.
const audio = document.getElementById("a");
audio.addEventListener("ended", () => chrome.storage.local.remove("nowPlaying"));

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg?.target !== "offscreen") return;
  switch (msg.cmd) {
    case "play":
      audio.src = msg.src;
      audio.play().then(() => reply(true), (e) => reply(String(e)));
      return true;
    case "stop":
      audio.pause();
      audio.removeAttribute("src");
      reply(true);
      break;
    case "toggle":
      if (audio.paused) audio.play(); else audio.pause();
      reply(!audio.paused);
      break;
    case "status":
      reply({ playing: !audio.paused, time: audio.currentTime, duration: audio.duration || 0, src: audio.src });
      break;
  }
});
