(() => {
  const state = {
    videos: [],
    selectedVideo: null,
    activeRun: null,
    tracks: [],
    selectedTrack: null,
    observationsByTrack: new Map(),
    showAllOverlay: true,
    pollTimer: null,
  };

  const el = {
    healthBanner: document.getElementById("healthBanner"),
    uploadForm: document.getElementById("uploadForm"),
    videoFile: document.getElementById("videoFile"),
    uploadBtn: document.getElementById("uploadBtn"),
    uploadMsg: document.getElementById("uploadMsg"),
    refreshVideosBtn: document.getElementById("refreshVideosBtn"),
    videoList: document.getElementById("videoList"),
    runPanel: document.getElementById("runPanel"),
    processBtn: document.getElementById("processBtn"),
    retryBtn: document.getElementById("retryBtn"),
    runMeta: document.getElementById("runMeta"),
    videoPlayer: document.getElementById("videoPlayer"),
    bboxCanvas: document.getElementById("bboxCanvas"),
    showAllOverlay: document.getElementById("showAllOverlay"),
    playerTimestamp: document.getElementById("playerTimestamp"),
    timelineBar: document.getElementById("timelineBar"),
    timelineHint: document.getElementById("timelineHint"),
    filterForm: document.getElementById("filterForm"),
    filterClass: document.getElementById("filterClass"),
    filterFromSec: document.getElementById("filterFromSec"),
    filterToSec: document.getElementById("filterToSec"),
    filterRunId: document.getElementById("filterRunId"),
    tracksSummary: document.getElementById("tracksSummary"),
    tracksTbody: document.getElementById("tracksTbody"),
    exportJsonBtn: document.getElementById("exportJsonBtn"),
    exportCsvBtn: document.getElementById("exportCsvBtn"),
  };

  const CLASS_COLORS = {
    person: "#22c55e",
    car: "#3b82f6",
    truck: "#f59e0b",
    bus: "#ec4899",
    motorcycle: "#a855f7",
    bicycle: "#06b6d4",
  };

  function fmtMs(ms) {
    const safe = Math.max(0, Math.round(ms || 0));
    const totalSec = Math.floor(safe / 1000);
    const min = Math.floor(totalSec / 60);
    const sec = totalSec % 60;
    const rem = safe % 1000;
    return `${String(min).padStart(2, "0")}:${String(sec).padStart(2, "0")}.${String(rem).padStart(3, "0")}`;
  }

  async function apiJson(url, options = {}) {
    const res = await fetch(url, options);
    const text = await res.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = { detail: text };
    }
    if (!res.ok) {
      throw new Error((data && data.detail) || `HTTP ${res.status}`);
    }
    return data;
  }

  async function loadHealth() {
    try {
      const h = await apiJson("/api/health");
      const devLabel = h.cuda_available ? "CUDA GPU" : "CPU fallback";
      if (h.warnings && h.warnings.length > 0) {
        el.healthBanner.textContent = `${devLabel} · Cảnh báo: ${h.warnings[0]}`;
        el.healthBanner.className = "health-banner warn";
      } else {
        el.healthBanner.textContent = `Sẵn sàng · ${devLabel} · ffprobe OK`;
        el.healthBanner.className = "health-banner";
      }
    } catch (err) {
      el.healthBanner.textContent = `Lỗi kết nối backend: ${err.message}`;
      el.healthBanner.className = "health-banner warn";
    }
  }

  async function loadVideos(autoSelectId = null) {
    const res = await apiJson("/api/videos");
    state.videos = res.items || [];
    renderVideoList();
    if (autoSelectId) {
      const target = state.videos.find((v) => v.id === autoSelectId);
      if (target) await selectVideo(target);
    } else if (state.selectedVideo) {
      const refreshed = state.videos.find((v) => v.id === state.selectedVideo.id);
      if (refreshed) {
        state.selectedVideo = refreshed;
        renderVideoList();
      }
    }
  }

  function renderVideoList() {
    el.videoList.innerHTML = "";
    if (!state.videos.length) {
      el.videoList.innerHTML = '<div class="muted">Chưa có video nào. Hãy tải lên file MP4.</div>';
      return;
    }
    for (const v of state.videos) {
      const item = document.createElement("div");
      item.className = `video-item ${state.selectedVideo && state.selectedVideo.id === v.id ? "active" : ""}`;
      const status = v.latest_run_status || "chưa chạy";
      const statusCls = v.latest_run_status ? `status-${v.latest_run_status}` : "";
      item.innerHTML = `
        <div class="video-item-title">${v.original_filename}</div>
        <div class="video-item-sub">
          <span>${fmtMs(v.duration_ms)} · ${v.width}x${v.height} · ${v.fps}fps</span>
          <span class="status-pill ${statusCls}">${status}</span>
        </div>
      `;
      item.addEventListener("click", () => selectVideo(v));
      el.videoList.appendChild(item);
    }
  }

  async function selectVideo(video) {
    state.selectedVideo = video;
    state.selectedTrack = null;
    state.observationsByTrack = new Map();
    renderVideoList();
    clearCanvas();

    el.runPanel.hidden = false;
    el.exportJsonBtn.disabled = false;
    el.exportCsvBtn.disabled = false;

    el.videoPlayer.src = `/api/videos/${video.id}/stream`;
    el.videoPlayer.load();

    if (video.latest_run_id) {
      await fetchRunStatus(video.latest_run_id);
    } else {
      state.activeRun = null;
      renderRunMeta();
    }

    await searchTracks();
  }

  async function fetchRunStatus(runId) {
    try {
      const run = await apiJson(`/api/runs/${runId}`);
      state.activeRun = run;
      renderRunMeta();
      if (run.status === "queued" || run.status === "processing") {
        scheduleRunPoll(run.id);
      } else {
        stopRunPoll();
        if (run.status === "completed") {
          await loadVideos();
          await searchTracks();
        }
      }
    } catch (err) {
      el.runMeta.textContent = `Lỗi đọc job: ${err.message}`;
    }
  }

  function scheduleRunPoll(runId) {
    stopRunPoll();
    state.pollTimer = setTimeout(() => fetchRunStatus(runId), 1000);
  }

  function stopRunPoll() {
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
  }

  function renderRunMeta() {
    const run = state.activeRun;
    if (!run) {
      el.runMeta.textContent = "Chưa có job xử lý nào cho video này.";
      el.retryBtn.hidden = true;
      return;
    }
    const est = run.total_frames_estimate ? ` / ~${run.total_frames_estimate}` : "";
    const errHtml = run.error_message ? `<div style="color:#fca5a5">Lỗi: ${run.error_message}</div>` : "";
    el.runMeta.innerHTML = `
      <div>Run: <span class="mono">${run.id}</span></div>
      <div>Trạng thái: <span class="status-pill status-${run.status}">${run.status}</span></div>
      <div>Tiến độ: ${run.progress_frames}${est} frames · Model: ${run.model_name}</div>
      ${errHtml}
    `;
    el.retryBtn.hidden = run.status !== "failed" && run.status !== "completed";
  }

  async function searchTracks() {
    if (!state.selectedVideo) return;
    const params = new URLSearchParams({ video_id: state.selectedVideo.id, limit: "200" });
    if (el.filterClass.value) params.set("class_name", el.filterClass.value);
    if (el.filterFromSec.value !== "") {
      params.set("from_ms", String(Math.round(Number(el.filterFromSec.value) * 1000)));
    }
    if (el.filterToSec.value !== "") {
      params.set("to_ms", String(Math.round(Number(el.filterToSec.value) * 1000)));
    }
    if (el.filterRunId.value.trim()) {
      params.set("run_id", el.filterRunId.value.trim());
    }

    const res = await apiJson(`/api/tracks?${params.toString()}`);
    state.tracks = res.items || [];
    el.tracksSummary.textContent = `Tìm thấy ${res.total} track (hiển thị ${state.tracks.length}).`;

    const obsParams = new URLSearchParams();
    if (el.filterClass.value) obsParams.set("class_name", el.filterClass.value);
    if (el.filterFromSec.value !== "") {
      obsParams.set("from_ms", String(Math.round(Number(el.filterFromSec.value) * 1000)));
    }
    if (el.filterToSec.value !== "") {
      obsParams.set("to_ms", String(Math.round(Number(el.filterToSec.value) * 1000)));
    }
    if (el.filterRunId.value.trim()) {
      obsParams.set("run_id", el.filterRunId.value.trim());
    }
    const obsQuery = obsParams.toString();
    const obsList = await apiJson(
      `/api/videos/${state.selectedVideo.id}/observations${obsQuery ? `?${obsQuery}` : ""}`
    );
    const grouped = new Map();
    for (const obs of obsList) {
      let arr = grouped.get(obs.track_id);
      if (!arr) {
        arr = [];
        grouped.set(obs.track_id, arr);
      }
      arr.push(obs);
    }
    state.observationsByTrack = grouped;

    renderTracksTable();
    renderTimeline();
    drawOverlayAtCurrentTime();
  }

  function renderTracksTable() {
    el.tracksTbody.innerHTML = "";
    if (!state.tracks.length) {
      el.tracksTbody.innerHTML = '<tr><td colspan="6" class="muted">Không có track phù hợp.</td></tr>';
      return;
    }
    for (const t of state.tracks) {
      const tr = document.createElement("tr");
      if (state.selectedTrack && state.selectedTrack.track_id === t.track_id) {
        tr.className = "active";
      }
      tr.innerHTML = `
        <td class="mono">#${t.tracker_local_id}</td>
        <td>${t.class_name}</td>
        <td class="mono">${fmtMs(t.first_seen_ms)}</td>
        <td class="mono">${fmtMs(t.last_seen_ms)}</td>
        <td>${t.num_observations}</td>
        <td>${t.avg_confidence.toFixed(2)}</td>
      `;
      tr.addEventListener("click", () => selectTrack(t));
      el.tracksTbody.appendChild(tr);
    }
  }

  function renderTimeline() {
    el.timelineBar.innerHTML = "";
    if (!state.selectedVideo || !state.tracks.length) {
      el.timelineHint.textContent = "";
      return;
    }
    const dur = Math.max(1, state.selectedVideo.duration_ms);
    el.timelineHint.textContent = `${state.tracks.length} đoạn xuất hiện`;
    for (const t of state.tracks) {
      const leftPct = Math.max(0, Math.min(100, (t.first_seen_ms / dur) * 100));
      const widthPct = Math.max(0.8, ((t.last_seen_ms - t.first_seen_ms) / dur) * 100);
      const seg = document.createElement("div");
      seg.className = `timeline-seg ${state.selectedTrack && state.selectedTrack.track_id === t.track_id ? "active" : ""}`;
      seg.style.left = `${leftPct}%`;
      seg.style.width = `${Math.min(100 - leftPct, widthPct)}%`;
      seg.style.background = CLASS_COLORS[t.class_name] || "#38bdf8";
      seg.title = `#${t.tracker_local_id} ${t.class_name} (${fmtMs(t.first_seen_ms)} - ${fmtMs(t.last_seen_ms)})`;
      seg.addEventListener("click", () => selectTrack(t));
      el.timelineBar.appendChild(seg);
    }
  }

  async function selectTrack(track) {
    state.selectedTrack = track;
    renderTracksTable();
    renderTimeline();

    if (!state.observationsByTrack.has(track.track_id)) {
      const trackObs = await apiJson(`/api/tracks/${track.track_id}/observations`);
      state.observationsByTrack.set(track.track_id, trackObs);
    }
    const seekSec = Math.max(0, (track.clip_start_ms ?? Math.max(0, track.first_seen_ms - 3000)) / 1000);
    el.videoPlayer.currentTime = seekSec;
    try {
      await el.videoPlayer.play();
    } catch {
      // Autoplay might be blocked if user hasn't interacted yet
    }
    drawOverlayAtCurrentTime();
  }

  function findNearestObservation(observations, currentMs, maxDeltaMs) {
    if (!observations.length) return null;
    let lo = 0;
    let hi = observations.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (observations[mid].timestamp_ms < currentMs) lo = mid + 1;
      else hi = mid;
    }
    let best = observations[lo];
    if (lo > 0 && Math.abs(observations[lo - 1].timestamp_ms - currentMs) < Math.abs(best.timestamp_ms - currentMs)) {
      best = observations[lo - 1];
    }
    return Math.abs(best.timestamp_ms - currentMs) <= maxDeltaMs ? best : null;
  }

  function clearCanvas() {
    const ctx = el.bboxCanvas.getContext("2d");
    ctx.clearRect(0, 0, el.bboxCanvas.width, el.bboxCanvas.height);
  }

  function drawTrackBox(ctx, track, obs, scale, offsetX, offsetY, isSelected) {
    const x = offsetX + obs.x1 * scale;
    const y = offsetY + obs.y1 * scale;
    const w = (obs.x2 - obs.x1) * scale;
    const h = (obs.y2 - obs.y1) * scale;

    const color = CLASS_COLORS[track.class_name] || "#22c55e";
    if (isSelected) {
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 4.5;
      ctx.strokeRect(x, y, w, h);
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = isSelected ? 2.5 : 2;
    ctx.strokeRect(x, y, w, h);

    const label = `#${track.tracker_local_id} ${track.class_name} ${obs.confidence.toFixed(2)}`;
    ctx.font = "600 12px system-ui, sans-serif";
    const textW = ctx.measureText(label).width + 10;
    const labelY = Math.max(18, y);
    ctx.fillStyle = color;
    ctx.fillRect(x, labelY - 18, textW, 18);
    ctx.fillStyle = "#020617";
    ctx.fillText(label, x + 5, labelY - 5);
  }

  function drawOverlayAtCurrentTime() {
    const videoEl = el.videoPlayer;
    const canvas = el.bboxCanvas;
    const currentMs = Math.round((videoEl.currentTime || 0) * 1000);
    el.playerTimestamp.textContent = fmtMs(currentMs);

    const rect = canvas.getBoundingClientRect();
    if (canvas.width !== Math.round(rect.width) || canvas.height !== Math.round(rect.height)) {
      canvas.width = Math.max(1, Math.round(rect.width));
      canvas.height = Math.max(1, Math.round(rect.height));
    }

    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const vw = videoEl.videoWidth || (state.selectedVideo && state.selectedVideo.width) || 0;
    const vh = videoEl.videoHeight || (state.selectedVideo && state.selectedVideo.height) || 0;
    if (!vw || !vh) return;

    const fps = (state.selectedVideo && state.selectedVideo.fps) || 15;
    const maxDeltaMs = Math.max(120, Math.round(1500 / fps));

    const tracksToDraw = state.showAllOverlay
      ? state.tracks
      : state.selectedTrack
        ? [state.selectedTrack]
        : [];
    if (!tracksToDraw.length) return;

    // Account for object-fit: contain letterboxing inside canvas
    const scale = Math.min(canvas.width / vw, canvas.height / vh);
    const drawW = vw * scale;
    const drawH = vh * scale;
    const offsetX = (canvas.width - drawW) / 2;
    const offsetY = (canvas.height - drawH) / 2;

    const selectedId = state.selectedTrack ? state.selectedTrack.track_id : null;
    let selectedHit = null;

    for (const track of tracksToDraw) {
      if (currentMs < track.first_seen_ms - maxDeltaMs || currentMs > track.last_seen_ms + maxDeltaMs) {
        continue;
      }
      const obsList = state.observationsByTrack.get(track.track_id);
      if (!obsList || !obsList.length) continue;
      const obs = findNearestObservation(obsList, currentMs, maxDeltaMs);
      if (!obs) continue;

      if (track.track_id === selectedId) {
        selectedHit = { track, obs };
      } else {
        drawTrackBox(ctx, track, obs, scale, offsetX, offsetY, false);
      }
    }

    if (selectedHit) {
      drawTrackBox(ctx, selectedHit.track, selectedHit.obs, scale, offsetX, offsetY, true);
    }
  }

  // Event bindings
  el.uploadForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const file = el.videoFile.files[0];
    if (!file) return;
    el.uploadBtn.disabled = true;
    el.uploadMsg.className = "status-msg";
    el.uploadMsg.textContent = "Đang tải lên và probe video...";
    try {
      const fd = new FormData();
      fd.append("file", file);
      const uploaded = await apiJson("/api/videos", { method: "POST", body: fd });
      el.uploadMsg.textContent = uploaded.duplicate_of_video_id
        ? `Đã tải lên (${uploaded.id}). Lưu ý: trùng sha256 với ${uploaded.duplicate_of_video_id}.`
        : `Đã tải lên thành công (${uploaded.id}).`;
      el.videoFile.value = "";
      await loadVideos(uploaded.id);
    } catch (err) {
      el.uploadMsg.className = "status-msg error";
      el.uploadMsg.textContent = `Upload thất bại: ${err.message}`;
    } finally {
      el.uploadBtn.disabled = false;
    }
  });

  el.refreshVideosBtn.addEventListener("click", () => loadVideos());

  el.processBtn.addEventListener("click", async () => {
    if (!state.selectedVideo) return;
    try {
      const run = await apiJson(`/api/videos/${state.selectedVideo.id}/process`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      state.activeRun = run;
      renderRunMeta();
      scheduleRunPoll(run.id);
    } catch (err) {
      el.runMeta.textContent = `Không thể tạo job: ${err.message}`;
    }
  });

  el.retryBtn.addEventListener("click", async () => {
    if (!state.activeRun) return;
    try {
      const newRun = await apiJson(`/api/runs/${state.activeRun.id}/retry`, { method: "POST" });
      state.activeRun = newRun;
      renderRunMeta();
      scheduleRunPoll(newRun.id);
    } catch (err) {
      el.runMeta.textContent = `Retry thất bại: ${err.message}`;
    }
  });

  el.filterForm.addEventListener("submit", (e) => {
    e.preventDefault();
    searchTracks();
  });

  el.exportJsonBtn.addEventListener("click", () => {
    if (!state.selectedVideo) return;
    const runParam = el.filterRunId.value.trim() ? `&run_id=${encodeURIComponent(el.filterRunId.value.trim())}` : "";
    window.open(`/api/videos/${state.selectedVideo.id}/export?format=json${runParam}`, "_blank");
  });

  el.exportCsvBtn.addEventListener("click", () => {
    if (!state.selectedVideo) return;
    const runParam = el.filterRunId.value.trim() ? `&run_id=${encodeURIComponent(el.filterRunId.value.trim())}` : "";
    window.open(`/api/videos/${state.selectedVideo.id}/export?format=csv${runParam}`, "_blank");
  });

  if (el.showAllOverlay) {
    state.showAllOverlay = el.showAllOverlay.checked;
    el.showAllOverlay.addEventListener("change", () => {
      state.showAllOverlay = el.showAllOverlay.checked;
      drawOverlayAtCurrentTime();
    });
  }

  el.videoPlayer.addEventListener("timeupdate", drawOverlayAtCurrentTime);
  el.videoPlayer.addEventListener("seeked", drawOverlayAtCurrentTime);
  window.addEventListener("resize", drawOverlayAtCurrentTime);

  function animationTick() {
    if (!el.videoPlayer.paused && !el.videoPlayer.ended) {
      drawOverlayAtCurrentTime();
    }
    requestAnimationFrame(animationTick);
  }

  loadHealth();
  loadVideos();
  requestAnimationFrame(animationTick);
})();
