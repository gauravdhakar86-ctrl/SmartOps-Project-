const API_BASE_URL = "http://127.0.0.1:8000";

export function getAccessToken() {
  return sessionStorage.getItem("smartops_access_token");
}

export function getCurrentUser() {
  const user = sessionStorage.getItem("smartops_user");

  if (!user) return null;

  try {
    return JSON.parse(user);
  } catch {
    sessionStorage.removeItem("smartops_user");
    return null;
  }
}

export function saveSession(data) {
  if (!data?.access_token || !data?.user) {
    throw new Error("Invalid login response");
  }

  sessionStorage.setItem(
    "smartops_access_token",
    data.access_token
  );

  sessionStorage.setItem(
    "smartops_user",
    JSON.stringify(data.user)
  );
}

export function clearSession() {
  sessionStorage.removeItem("smartops_access_token");
  sessionStorage.removeItem("smartops_user");
}

export async function apiFetch(path, options = {}) {
  const token = getAccessToken();

  const headers = new Headers(options.headers || {});

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      ...options,
      headers
    }
  );

  if (response.status === 401 && token) {
    clearSession();
    window.dispatchEvent(new Event("smartops:unauthorized"));
  }

  return response;
}

export { API_BASE_URL };
