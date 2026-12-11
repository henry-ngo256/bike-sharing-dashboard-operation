(() => {
  const tableBody = document.getElementById("visitors-tbody");
  const summary = document.getElementById("visit-summary");
  const errorMessage = document.getElementById("visit-error");
  const clearButton = document.getElementById("clear-visits");
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content ?? "";

  const formatDate = (value) => {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
  };

  const showError = (message) => {
    errorMessage.textContent = message;
    errorMessage.hidden = false;
  };

  const loadVisits = async () => {
    errorMessage.hidden = true;
    try {
      const response = await fetch("/api/admin/visits", { headers: { Accept: "application/json" } });
      if (response.status === 401) {
        window.location.assign("/admin");
        return;
      }
      if (!response.ok) throw new Error("Không tải được nhật ký truy cập.");
      const data = await response.json();
      summary.textContent = `${data.total_visits} lượt truy cập · ${data.unique_ips} địa chỉ IP`;
      tableBody.replaceChildren();
      if (!data.visitors.length) {
        const row = tableBody.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 4;
        cell.className = "empty-cell";
        cell.textContent = "Chưa có lượt truy cập nào.";
        return;
      }
      for (const visitor of data.visitors) {
        const row = tableBody.insertRow();
        for (const value of [
          visitor.ip_address,
          visitor.visit_count,
          formatDate(visitor.first_visit),
          formatDate(visitor.last_visit),
        ]) {
          row.insertCell().textContent = String(value);
        }
      }
    } catch (error) {
      showError(error instanceof Error ? error.message : "Đã xảy ra lỗi khi tải nhật ký.");
      summary.textContent = "Không tải được dữ liệu.";
    }
  };

  clearButton.addEventListener("click", async () => {
    if (!window.confirm("Bạn có chắc muốn xóa toàn bộ nhật ký IP?")) return;
    clearButton.disabled = true;
    try {
      const response = await fetch("/api/admin/visits", {
        method: "DELETE",
        headers: { "X-CSRF-Token": csrfToken, Accept: "application/json" },
      });
      if (response.status === 401) {
        window.location.assign("/admin");
        return;
      }
      if (!response.ok) throw new Error("Không thể xóa nhật ký truy cập.");
      await loadVisits();
    } catch (error) {
      showError(error instanceof Error ? error.message : "Đã xảy ra lỗi khi xóa nhật ký.");
    } finally {
      clearButton.disabled = false;
    }
  });

  loadVisits();
})();
