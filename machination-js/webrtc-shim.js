let __machination_console_log = console.log;
let __machination_console_trace = console.trace;

let __RTCPeerConnection = RTCPeerConnection;

RTCPeerConnection = class RTCPeerConnection extends __RTCPeerConnection {
  constructor(...args) {
    __machination_log(...args);
    super();
    super.addEventListener("icecandidate", this.__machination_on_icecandidate);
    super.addEventListener(
      "icegatheringstatechange",
      this.__machination_on_icegatheringstatechange
    );

    // Machination state handling
    this.__machination_id = window.crypto.randomUUID();
    this.__machination_local_description = null;
    this.__machination_remote_description = null;
    this.__machination_icegatheringstate = "new";

    super.addEventListener("signalingstatechange", function (ev) {
      __machination_log("signalingstatechange " + this.signalingState);
    });
    __machination_webrtc_register({ object: this, args: args });
  }

  // Because localDescription is not async, the stored value needs to be continually updated when the relevant information changes.
  get localDescription() {
    return this.__machination_local_description;
  }

  get remoteDescription() {
    return this.__machination_remote_description;
  }

  get iceGatheringState() {
    return this.__machination_icegatheringstate;
  }

  addTrack(track, ...args) {
    // schedule the call in machination, this may run later
    let mach_data = {
      id: track.id,
      kind: track.kind,
    };
    __machination_webrtc_add_track(this.__machination_id, mach_data);

    return super.addTrack(track, ...args);
  }

  createOffer(...args) {
    // returns a promise
    return __machination_webrtc_create_offer(this.__machination_id, ...args);
  }

  createAnswer(...args) {
    // returns a promise
    return __machination_webrtc_create_answer(this.__machination_id, ...args);
  }

  setLocalDescription(...args) {
    // returns a promise
    return __machination_webrtc_set_local_description(
      this.__machination_id,
      ...args
    ).then((dsc) => {
      // new RTCSessionDescription(options) is deprecated. However, at least BigBlueButton depends on this.localDescription being delivered as this DOM object instead of the generic object style.
      dsc = new RTCSessionDescription(dsc);
      this.__machination_local_description = dsc;
    });
  }

  setRemoteDescription(...args) {
    // returns a promise
    return __machination_webrtc_set_remote_description(
      this.__machination_id,
      ...args
    );
  }

  addIceCandidate(...args) {
    // returns a promise
    return __machination_webrtc_add_ice_candidate(
      this.__machination_id,
      ...args
    );
  }

  addTransceiver(trackOrKind, ...args) {
    if (args.length >= 1 && typeof args[0].sendEncodings !== "undefined") {
      args[0].sendEncodings = args[0].sendEncodings.slice(0, 1);
    }
    return super.addTransceiver(trackOrKind, ...args);
  }

  createDataChannel(...args) {
    if (args.length >= 2 && args[1].negotiated == true) {
      __machination_log(
        "Adding pre-negotiated data channel; this is not yet supported."
      );
    }
    // This may be racey if an out-of-band channel is immediately used.
    __machination_webrtc_create_data_channel(this.__machination_id, ...args);
    return super.createDataChannel(...args);
  }

  close() {
    // schedules promises in the background
    __machination_log("pc.close called");
    __machination_webrtc_close(this.__machination_id);
  }

  __machination_create_browser_offer(...args) {
    // return a promise
    return super.createOffer(...args);
  }

  __machination_create_browser_answer(...args) {
    // return a promise
    return super.createAnswer(...args);
  }

  __machination_set_local_description(...args) {
    // return a promise
    return super.setLocalDescription(...args);
  }

  __machination_set_client_local_description(dsc) {
    // synchronous call
    this.__machination_local_description = new RTCSessionDescription(dsc);
  }

  __machination_set_client_remote_description(dsc) {
    // synchronous call
    this.__machination_remote_description = new RTCSessionDescription(dsc);
  }

  __machination_set_client_icegatheringstate(state) {
    // synchronous call
    this.__machination_icegatheringstate = state;
  }

  __machination_get_local_description() {
    // synchronous return
    return super.localDescription;
  }
  __machination_get_remote_description() {
    // synchronous return
    return super.remoteDescription;
  }

  __machination_set_remote_description(...args) {
    // return a promise
    return super.setRemoteDescription(...args);
  }

  __machination_add_ice_candidate(...args) {
    // return a promise
    return super.addIceCandidate(...args);
  }

  __machination_close() {
    super.close();
  }

  __machination_on_icecandidate(event) {
    if (typeof event.__machination_seen === "undefined") {
      let candidate = null;
      if (event.candidate !== null) {
        candidate = event.candidate.toJSON();
        candidate.url = event.candidate.url;
      }
      __machination_webrtc_on_icecandidate(this.__machination_id, candidate);
      event.stopImmediatePropagation();
    }
  }
  __machination_client_on_icecandidate(candidate_dict) {
    let candidate = null;
    if (candidate_dict !== null) {
      candidate = new RTCIceCandidate(candidate_dict);
      // "url" parameter ignored in constructor, define it here.
      Object.defineProperty(candidate, "url", {
        value: candidate_dict.url,
      });
    }
    var event = new RTCPeerConnectionIceEvent("icecandidate", {
      candidate: candidate,
    });
    event.__machination_seen = true;

    this.dispatchEvent(event);
  }

  __machination_on_icegatheringstatechange(event) {
    if (typeof event.__machination_seen === "undefined") {
      __machination_webrtc_on_icegatheringstatechange(
        this.__machination_id,
        super.iceGatheringState
      );
      event.stopImmediatePropagation();
    }
  }
  __machination_client_on_icegatheringstatechange() {
    var event = new Event("icegatheringstatechange");
    event.__machination_seen = true;

    this.dispatchEvent(event);
  }
};

let __RTCRtpSender_get_parameters = RTCRtpSender.prototype.getParameters;

RTCRtpSender.prototype.getParameters = function () {
  let parameters = __RTCRtpSender_get_parameters.bind(this)();
  __machination_console_log("Param get: ", parameters);
  this.__stored_parameters = parameters;
  return parameters;
};

let __RTCRtpSender_set_parameters = RTCRtpSender.prototype.setParameters;

RTCRtpSender.prototype.setParameters = async function (parameters) {
  __machination_console_log(
    "Param change requested: ",
    this.__stored_parameters,
    parameters
  );
  if (
    this.__stored_parameters.encodings &&
    parameters.encodings &&
    this.__stored_parameters.encodings.length != 0 &&
    parameters.encodings.length == this.__stored_parameters.encodings.length
  ) {
    for (let i = 0; i < parameters.encodings.length; i++) {
      this.__stored_parameters.encodings[i].active =
        parameters.encodings[i].active;
    }
  }
  __RTCRtpSender_set_parameters.bind(this)(this.__stored_parameters);
  __machination_console_log(
    "Parameter change:",
    parameters,
    this.__stored_parameters
  );
};

// { kind: [ c.mimeType for c in codecs ] for kind, codecs in aiortc.codecs.CODECS.items() }
const __aiortc_codecs = {
  audio: ["audio/opus", "audio/G722", "audio/PCMU", "audio/PCMA"],
  video: [
    "video/VP8",
    "video/rtx",
    "video/H264",
    "video/rtx",
    "video/H264",
    "video/rtx",
  ],
};

// { kind: [ ext.uri for ext in headerExtensions ] for kind, headerExtensions in aiortc.codecs.HEADER_EXTENSIONS.items() }
const __aiortc_headerExtensions = {
  audio: [
    "urn:ietf:params:rtp-hdrext:sdes:mid",
    "urn:ietf:params:rtp-hdrext:ssrc-audio-level",
  ],
  video: [
    "urn:ietf:params:rtp-hdrext:sdes:mid",
    "http://www.webrtc.org/experiments/rtp-hdrext/abs-send-time",
  ],
};

let __RTCRtpReceiver_get_capabilities = RTCRtpSender.getCapabilities;

RTCRtpReceiver.getCapabilities = function (kind) {
  const browserCapabilities = __RTCRtpReceiver_get_capabilities(kind);

  return {
    codecs: browserCapabilities.codecs.filter(
      (i) => i.mimeType in __aiortc_codecs
    ),
    headerExtensions: browserCapabilities.headerExtensions.filter(
      (i) => i.uri in __aiortc_headerExtensions
    ),
  };
};

HTMLMediaElement.prototype.setSinkId = function (sinkId) {
  return new Promise((resolve) => {
    resolve(undefined);
  });
};
AudioContext.prototype.setSinkId = function (sinkId) {
  return new Promise((resolve) => {
    resolve(undefined);
  });
};

// Disable events on page close
let __ignore_unload = false;
if (__ignore_unload) {
  let disabled_events = ["unload", "beforeunload", "pagehide"];

  let __window_addEventListener = window.addEventListener.bind(window);
  window.addEventListener = function (type, ...args) {
    if (!disabled_events.includes(type)) {
      __window_addEventListener(type, ...args);
    }
  };

  for (ev of disabled_events) {
    Object.defineProperty(window, "on" + ev, {
      get() {
        return function (...args) {};
      },
      set(value) {},
    });
  }
}
