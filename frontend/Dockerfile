# Radii POC - frontend (Vite dev server)
FROM node:20-alpine

WORKDIR /app

COPY package.json ./
COPY package-lock.json* ./

RUN npm install

COPY . .

ENV HOST=0.0.0.0
ENV VITE_API_PROXY_TARGET=http://web:8000

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host"]
