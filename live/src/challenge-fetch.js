// This is the only network call in the self-check. The offline build swaps
// this adapter out for a local lookup of the same bundled snapshot.
export async function fetchSnapshot(host, request = fetch) {
  let response, payload;
  try {
    response = await request(
      "/api/v1/estimates?url=" + encodeURIComponent(host),
    );
    payload = await response.json();
  } catch {
    throw new Error("无法读取快照，请检查网络或稍后再试。");
  }
  if (!response.ok)
    throw new Error(payload.error?.message || "无法查询，请稍后再试。");
  return payload.data;
}
