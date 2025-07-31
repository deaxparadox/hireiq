FROM node:18-alpine

WORKDIR /app

# Install dependencies
COPY package*.json ./
RUN npm install

# Copy your code
COPY . .

# Build the app
RUN npm run build

# Run the app
CMD ["npm", "start"]