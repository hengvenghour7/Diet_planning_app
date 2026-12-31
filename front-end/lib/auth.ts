export function getUserIdFromToken() {
  if (typeof window === "undefined") return null;
  const token = localStorage.getItem("access_token");
  if (!token) return null;

  try {
    const parts = token.split(".");
    if (parts.length !== 3 || !parts.every(Boolean)) return null;
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const decodedPayload = JSON.parse(atob(base64));
    if (typeof decodedPayload.id !== "string" || !decodedPayload.id) return null;
    if (decodedPayload.exp !== undefined &&
        (typeof decodedPayload.exp !== "number" || decodedPayload.exp * 1000 <= Date.now())) return null;
    return decodedPayload.id;
  } catch {
    return null;
  }
}
