const axios = require('axios');
const fs = require('fs');
const FormData = require('form-data');

async function test() {
  const formData = new FormData();
  formData.append('file', fs.createReadStream('uploads/1e7b17d5-325f-4ef1-8160-67f5492e5f77.pdf'), {
    filename: 'test.pdf',
    contentType: 'application/pdf',
  });
  formData.append('document_id', '12345');
  formData.append('file_type', 'pdf');
  formData.append('providers', '[]');

  try {
    const res = await axios.post('http://localhost:8001/analyze', formData, {
      headers: formData.getHeaders(),
    });
    console.log('Success!', res.status);
  } catch (e) {
    console.log('Error:', e.response ? e.response.status : e.message);
    if (e.response && e.response.data) console.log(JSON.stringify(e.response.data));
  }
}

test();
