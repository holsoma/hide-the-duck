"use strict";

(() => {
  const panel = document.getElementById("voiceover");
  const film = document.querySelector(".demo-film video");
  const trackElement = film.querySelector("track");
  const track = trackElement.track;
  const cue = document.getElementById("voice-cue");
  const lines = document.getElementById("voice-lines");
  const start = document.getElementById("voice-start");
  const cancel = document.getElementById("voice-cancel");
  const status = document.getElementById("voice-status");
  const download = document.getElementById("voice-download");
  let active = null;
  let savedUrl = "";

  function showScript() {
    const cues = Array.from(track.cues || []);
    if (!cues.length) return;
    if (!lines.childElementCount) {
      for (const line of cues) {
        const row = document.createElement("p");
        const time = document.createElement("time");
        time.textContent = "0:" + String(Math.floor(line.startTime)).padStart(2, "0");
        row.append(time, line.text);
        lines.append(row);
      }
    }
    cue.textContent = (track.activeCues?.[0] || cues[0]).text;
  }
  track.addEventListener("cuechange", showScript);
  trackElement.addEventListener("load", showScript);
  panel.addEventListener("toggle", () => {
    if (panel.open) {
      if (track.mode === "disabled") track.mode = "hidden";
      film.preload = "auto";
      showScript();
    } else if (active) active.finish("Take cancelled.");
  });
  function openRecordingLink() {
    if (location.hash === "#voiceover") panel.open = true;
  }
  window.addEventListener("hashchange", openRecordingLink);
  openRecordingLink();

  const types = ["video/mp4;codecs=avc1,mp4a.40.2", "video/mp4",
    "video/webm;codecs=vp8,opus", "video/webm"];
  const type = window.MediaRecorder && types.find(t => MediaRecorder.isTypeSupported(t));
  if (!type || !navigator.mediaDevices?.getUserMedia || !HTMLCanvasElement.prototype.captureStream) {
    start.disabled = true;
    status.textContent = "This browser cannot record a dubbed video here. Use the timed script with a voice recorder, or open this page in a browser with recording support.";
    return;
  }

  function awaitEvent(target, name, signal) {
    return new Promise((resolve, reject) => {
      signal.throwIfAborted();
      const timer = setTimeout(() => done(false), 15000);
      const done = ok => {
        clearTimeout(timer);
        target.removeEventListener(name, ready);
        target.removeEventListener("error", failed);
        signal.removeEventListener("abort", failed);
        if (ok) resolve(); else reject(new Error("The film could not be prepared. Try again."));
      };
      const ready = () => done(true);
      const failed = () => done(false);
      target.addEventListener(name, ready);
      target.addEventListener("error", failed);
      signal.addEventListener("abort", failed, {once:true});
    });
  }

  start.addEventListener("click", async () => {
    if (active) return;
    const controller = new AbortController();
    const {signal} = controller;
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d", {alpha:false});
    const previous = {controls:film.controls, muted:film.muted, rate:film.playbackRate};
    let mic, capture, recorder, frame, completed = false;
    const chunks = [];

    function finish(message, complete = false) {
      if (signal.aborted) return;
      completed = complete;
      controller.abort();
      cancelAnimationFrame(frame);
      if (recorder && recorder.state !== "inactive") recorder.stop();
      for (const stream of [capture, mic]) stream?.getTracks().forEach(t => t.stop());
      film.pause();
      film.controls = previous.controls;
      film.muted = previous.muted;
      film.playbackRate = previous.rate;
      status.textContent = message;
      cancel.hidden = true;
      // MediaRecorder delivers its final data asynchronously.
      if (!completed) { active = null; start.disabled = false; }
    }
    active = {finish};
    start.disabled = true;
    cancel.hidden = false;
    status.textContent = "Waiting for microphone access…";
    try {
      mic = await navigator.mediaDevices.getUserMedia({audio:true});
      if (signal.aborted) { mic.getTracks().forEach(t => t.stop()); return; }
      mic.getAudioTracks()[0].addEventListener("ended", () => finish("Microphone disconnected. Start a new take."), {signal});
      film.pause();
      film.controls = false;
      film.muted = true;
      film.playbackRate = 1;
      if (film.readyState < HTMLMediaElement.HAVE_FUTURE_DATA) {
        const ready = awaitEvent(film, "canplay", signal);
        film.load();
        await ready;
      }
      if (film.currentTime !== 0) {
        const ready = awaitEvent(film, "seeked", signal);
        film.currentTime = 0;
        await ready;
      }
      canvas.width = film.videoWidth;
      canvas.height = film.videoHeight;
      context.drawImage(film, 0, 0);
      capture = canvas.captureStream(24);
      capture.addTrack(mic.getAudioTracks()[0]);
      recorder = new MediaRecorder(capture, {mimeType:type, videoBitsPerSecond:2500000});
      recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      recorder.onerror = () => finish("The browser could not finish recording. Please try a new take.");
      recorder.onstop = () => {
        if (!completed) return;
        if (chunks.length) {
          const blob = new Blob(chunks, {type:recorder.mimeType});
          if (savedUrl) URL.revokeObjectURL(savedUrl);
          savedUrl = URL.createObjectURL(blob);
          download.href = savedUrl;
          download.download = "b1-diagnosis-narrated." + (blob.type.startsWith("video/mp4") ? "mp4" : "webm");
          download.hidden = false;
          status.textContent = "Your dubbed video is ready to download.";
        } else status.textContent = "The recording was empty. Please try again.";
        start.disabled = false;
        active = null;
      };
      for (let seconds = 3; seconds > 0; seconds--) {
        status.textContent = "Start speaking in " + seconds + "…";
        await new Promise(resolve => setTimeout(resolve, 1000));
        if (signal.aborted) return;
      }
      function drawFrame() {
        context.drawImage(film, 0, 0);
        frame = requestAnimationFrame(drawFrame);
      }
      film.addEventListener("ended", () => finish("Preparing your video…", true), {once:true, signal});
      film.addEventListener("error", () => finish("Playback stopped. Please try again."), {signal});
      document.addEventListener("visibilitychange", () => {
        if (document.hidden) finish("Take cancelled when the tab was hidden.");
      }, {signal});
      recorder.start(1000);
      drawFrame();
      status.textContent = "Recording. Read the line above.";
      await film.play();
    } catch (error) {
      if (!signal.aborted) finish(error.name === "NotAllowedError"
        ? "Microphone or playback access was declined. Allow it in your browser, then try again."
        : "Recording could not start. Check your microphone and try again.");
    }
  });
  cancel.addEventListener("click", () => active?.finish("Take cancelled."));
  window.addEventListener("pagehide", () => active?.finish("Take cancelled."));
})();
