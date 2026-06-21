const form = document.getElementById('uploadForm');
const fileInput = document.getElementById('fileInput');
const fileLabel = document.getElementById('fileLabel');
const imagePreview = document.getElementById('imagePreview');
const previewContainer = document.getElementById('preview-container');
const resultDiv = document.getElementById('result');
const loadingDiv = document.getElementById('loading');

// Handle Image Preview
fileInput.addEventListener('change', function() {
    const file = this.files[0];
    if (file) {
        fileLabel.textContent = file.name;
        const reader = new FileReader();
        reader.onload = function(e) {
            imagePreview.src = e.target.result;
            previewContainer.classList.remove('hidden');
        }
        reader.readAsDataURL(file);
    }
});

// Handle Form Submission
form.addEventListener('submit', async function(e) {
    e.preventDefault();
    
    if (!fileInput.files[0]) {
        alert("Please select an image first!");
        return;
    }

    // UI Reset
    resultDiv.innerHTML = '';
    resultDiv.classList.add('hidden');
    loadingDiv.classList.remove('hidden');

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);

    try {
        const response = await fetch('/analyze', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();
        displayResult(data);
    } catch (error) {
        resultDiv.innerHTML = `<p style="color:red;">Error processing request.</p>`;
        resultDiv.classList.remove('hidden');
    } finally {
        loadingDiv.classList.add('hidden');
    }
});

function displayResult(data) {
    resultDiv.classList.remove('hidden');

    if (data.error) {
        resultDiv.innerHTML = `<div class="status-card warning"><h3>⚠️ Error</h3><p>${data.error}</p></div>`;
        return;
    }

    if (!data.is_wheat) {
        resultDiv.innerHTML = `<div class="status-card warning"><h3>⚠️ Not Wheat Detected</h3><p>The AI indicates this does not look like a wheat plant. Please upload a clear image of a wheat leaf or stalk.</p></div>`;
        return;
    }

    let cssClass = data.status === "Healthy" ? "healthy" : "diseased";
    let remediesHtml = data.remedies.map(r => `<li>${r}</li>`).join('');

    let html = `
        <div class="status-card ${cssClass}">
            <h2>Status: ${data.status}</h2>
            ${data.disease_name !== 'None' ? `<h3>Disease: ${data.disease_name}</h3>` : ''}
            <p><strong>Analysis:</strong> ${data.description}</p>
        </div>
    `;

    if (data.status !== "Healthy") {
        html += `
            <div class="status-card">
                <h3>💊 Recommended Remedies</h3>
                <ul>${remediesHtml}</ul>
            </div>
        `;
    }

    resultDiv.innerHTML = html;
}