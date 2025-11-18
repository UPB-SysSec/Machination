// Note: This implementation can weaken security requirements of GUM. In partcular, it is usually only available with secure origins and may be limited in iframes.
let __MediaDevices = navigator.mediaDevices;

class __MachDeviceInfo {
  constructor(deviceId, groupId, kind, label) {
    this._deviceId = deviceId;
    this._groupId = groupId;
    this._kind = kind;
    this._label = label;
  }

  get deviceId() {
    return this._deviceId;
  }

  get groupId() {
    return this._groupId;
  }

  get kind() {
    return this._kind;
  }

  get label() {
    return this._label;
  }

  toJSON() {
    return JSON.stringify({
      deviceId: this.deviceId,
      groupId: this.groupId,
      kind: this.kind,
      label: this.label,
    });
  }
}

let __MachMediaDevices = class MediaDevices extends EventTarget {
  constructor() {
    super();
    this.__devices = [];
    this.__devices_prepared = false;
    this.__devicechange_handler = null;
  }

  async getUserMedia(constraints) {
    // TODO: stream ids should be made to match the device IDs we claim to have.
    this.__prepare_devices();

    let stream = new MediaStream();
    if (constraints.video) {
      // ignores constraints; framerate, dimensions, deviceId, groupId
      // Returns a promise for a MediaStream; capture it from a canvas
      // Honoring constraints would mean that wen need multiple capture streams and multiple canvas elements.
      let canvas = this.__canvas;
      if (
        this.__canvas_track === undefined ||
        this.__canvas_track.readyState === "ended"
      ) {
        this.__canvas_track = canvas.captureStream(10.0).getTracks()[0];
      }
      stream.addTrack(this.__canvas_track);
    }
    if (constraints.audio) {
      // ignores constraints; consider: deviceId, groupId
      let msdst = this.__audio_context.createMediaStreamDestination();
      this.__audio_output.connect(msdst);
      for (const t of msdst.stream.getTracks()) {
        stream.addTrack(t);
      }
    }

    return stream;
  }

  async getDisplayMedia(options) {
    this.__prepare_devices();
    // ignores constraints; video, audio, framerate, dimensions

    // Returns a promise for a MediaStream; capture it from a canvas
    let stream = new MediaStream();
    let canvas = this.__canvas;
    if (
      this.__canvas_track === undefined ||
      this.__canvas_track.readyState === "ended"
    ) {
      this.__canvas_track = canvas.captureStream(10.0).getTracks()[0];
    }
    stream.addTrack(this.__canvas_track);

    return stream;
  }

  enumerateDevices() {
    return __machination_gum_enumerate_devices().then((result) =>
      result.map(
        (props) =>
          new __MachDeviceInfo(
            props.deviceId,
            props.groupId,
            props.kind,
            props.label
          )
      )
    );
  }

  getSupportedConstraints() {
    // Delegate to the browser; we will only inspect the constraints as needed later.
    return __MediaDevices.getSupportedConstraints();
  }

  get ondevicechange() {
    return this.__devicechange_handler;
  }

  set ondevicechange(handler) {
    if (this.__devicechange_handler) {
      this.removeEventListener("devicechange", this.__devicechange_handler);
    }
    if (typeof handler === "function") {
      this.__devicechange_handler = handler;
      this.addEventListener("devicechange", handler);
    } else {
      this.__devicechange_handler = null;
    }
  }

  // Populate the necessary canvas elements and prepare audio streams. Only called once per site.
  __prepare_devices() {
    if (this.__devices_prepared) {
      return;
    }

    // Prepare dummy camera
    let canvas = document.createElement("canvas");
    canvas.id = "machination_camera_0";
    canvas.width = 480;
    canvas.height = 360;
    canvas.style = "display: none";
    document.body.append(canvas);

    this.__canvas = canvas;
    this.__fill_thread();

    // Prepare dummy microphone.
    let audioContext = new AudioContext();
    let oscillator = audioContext.createOscillator();
    oscillator.frequency.value = 880;
    oscillator.type = "sine";
    let gain = audioContext.createGain();
    gain.gain.value = 0.75;
    oscillator.connect(gain);
    oscillator.start();

    this.__audio_context = audioContext;
    this.__audio_output = gain;
    this.__devices_prepared = true;
  }

  __fill_canvas(canvas, color) {
    let ctx = canvas.getContext("2d");
    ctx.fillStyle = color;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  }

  __fill_thread() {
    this.__fill_canvas(this.__canvas, "rgb(0, 0, 255)");
    setTimeout(() => {
      this.__fill_canvas(this.__canvas, "rgb(255, 0, 255)");
      setTimeout(this.__fill_thread.bind(this), 1000);
    }, 1000);
  }
};

let __machMediaDevices = new __MachMediaDevices();
Object.defineProperty(navigator, "mediaDevices", {
  get() {
    return __machMediaDevices;
  },
});
