FROM node:22-slim
WORKDIR /srv
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["npm", "run", "dev"]
