export function isLocalHostname(hostname: string): boolean {
  return (
    hostname === "localhost" ||
    hostname === "127.0.0.1" ||
    hostname === "::1" ||
    hostname.startsWith("192.168.") ||
    hostname.startsWith("10.")
  );
}

export function resolveApiBase(
  configuredUrl: string | undefined,
  locationHost?: string,
  locationProtocol = "http:"
): string | null {
  const configured = configuredUrl?.trim().replace(/\/+$/, "");
  if (configured) {
    if (
      locationHost &&
      !isLocalHostname(locationHost) &&
      /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(configured)
    ) {
      return null;
    }
    return configured;
  }
  if (locationHost) {
    if (!isLocalHostname(locationHost)) {
      return null;
    }
    return `${locationProtocol}//${locationHost}:8000`;
  }
  return "http://localhost:8000";
}
