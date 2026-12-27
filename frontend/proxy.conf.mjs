const port = Number(process.env.SHOPWISE_API_PORT || 8000);
if (!Number.isInteger(port) || port < 1024 || port > 65535) {
  throw new Error("Invalid SHOPWISE_API_PORT");
}
const target = `http://127.0.0.1:${port}`;
export default {
  "/api/**": { target, secure: false, changeOrigin: false },
  "/health": { target },
  "/ready": { target }
};
