document.getElementById('uploadForm').addEventListener('submit', async function(e) {
    e.preventDefault();
    
    const status = document.getElementById('status');
    status.textContent = "Uploading and processing...";
    
    const formData = new FormData();
    const fileInput = document.getElementById('files');
    
    for(let i=0; i<fileInput.files.length; i++){
        formData.append('files', fileInput.files[i]);
    }
    
    try {
        const response = await fetch('/api/upload/', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if(response.ok) {
            status.textContent = `Success: ${result.message}. Processed ${result.files.length} files.`;
        } else {
            status.textContent = `Error: ${result.error || 'Upload failed'}`;
        }
    } catch (error) {
        console.error(error);
        status.textContent = "An error occurred during upload.";
    }
});
