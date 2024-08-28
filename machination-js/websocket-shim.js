let __WebSocket = WebSocket

WebSocket = class WebSocket extends __WebSocket {
    constructor(...args) {
        super(...args);

        super.addEventListener("message", this.__machination_recv_from_server);
        super.addEventListener("close", this.__machination_close);

        this.__machination_id = window.crypto.randomUUID();
        __machination_ws_register(this);
    }

    send(data) {
        // This would throw InvalidStateError if the WebSocket is not ready to send data. This is not implemented here.
        __machination_ws_send(this.__machination_id, data);
    }

    __machination_send_to_server(data) {
        super.send(data);
    }

    __machination_recv_from_server(event) {
        if (typeof event.__machination_seen === "undefined") {
            __machination_ws_recv_from_server(this.__machination_id, event.data);
            event.stopImmediatePropagation();
        }
    }

    __machination_send_to_client(data) {
        var event = new MessageEvent("message", { data: data });
        event.__machination_seen = true;

        this.dispatchEvent(event);
    }

    __machination_close(event) {
        if (typeof event.__machination_seen === "undefined") {
            __machination_ws_close(this.__machination_id);
            event.stopImmediatePropagation();
        }
    }
}
