const http = require('http');
const fs = require('fs');
const path = require('path'); // Déclaré une seule fois ici !

const PORT = 3000;
const PUBLIC_DIR = path.join(__dirname, 'public');

// Dictionnaire des types MIME pour charger correctement les extensions
const MIME_TYPES = {
    '.html': 'text/html',
    '.css': 'text/css',
    '.js': 'text/javascript',
    '.json': 'application/json'
};

const server = http.createServer((req, res) => {
    // Gestion propre et sécurisée des chemins vers le dossier 'public'
    let filePath = path.join(PUBLIC_DIR, req.url === '/' ? 'index.html' : req.url);
    const extname = path.extname(filePath);
    let contentType = MIME_TYPES[extname] || 'application/octet-stream';

    // Lecture du fichier sur le disque
    fs.readFile(filePath, (error, content) => {
        if (error) {
            if (error.code === 'ENOENT') {
                res.writeHead(404, { 'Content-Type': 'text/html' });
                res.end('<h1>404 - Fichier Non Trouvé</h1>', 'utf-8');
            } else {
                res.writeHead(500);
                res.end(`Erreur serveur interne : ${error.code}`);
            }
        } else {
            // Succès : Envoi du fichier au navigateur avec le bon header
            res.writeHead(200, { 'Content-Type': contentType });
            res.end(content, 'utf-8');
        }
    });
});

// Lancement du serveur sur le port 3000
server.listen(PORT, () => {
    console.log(`\x1b[32m✔ [Node Server] Frontend disponible sur http://localhost:${PORT}\x1b[0m`);
});