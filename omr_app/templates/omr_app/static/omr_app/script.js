document.getElementById("uploadForm").addEventListener("submit", function (e) {
    e.preventDefault();

    const filesInput = document.getElementById("files");
    const status = document.getElementById("status");

    if (filesInput.files.length === 0) {
        status.innerText = "Please select files.";
        return;
    }

    const formData = new FormData();
    for (let file of filesInput.files) {
        formData.append("files", file);
    }

    status.innerText = "Uploading and processing...";

    fetch("/api/upload/", {
        method: "POST",
        body: formData,
        headers: {
            "X-CSRFToken": getCSRFToken()
        }
    })
    .then(response => response.json())
    .then(data => {
        status.innerText = data.message || "Upload complete";
    })
    .catch(err => {
        status.innerText = "Upload failed";
        console.error(err);
    });
});

function getCSRFToken() {
    let cookieValue = null;
    const cookies = document.cookie.split(';');
    for (let cookie of cookies) {
        cookie = cookie.trim();
        if (cookie.startsWith('csrftoken=')) {
            cookieValue = cookie.substring('csrftoken='.length);
            break;
        }
    }
    return cookieValue;
}
