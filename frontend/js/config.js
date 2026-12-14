// AgroDecide API configuration
(function (global) {
  const config = {
    BACKEND_URL:
      global.AGRO_BACKEND_URL || (global.location && global.location.hostname
        ? "http://" + global.location.hostname + ":8001"
        : "http://127.0.0.1:8001"),
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = config;
  } else {
    global.AgroConfig = config;
  }
})(typeof self !== "undefined" ? self : globalThis);
