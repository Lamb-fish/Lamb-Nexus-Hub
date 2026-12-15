FROM node:24-alpine AS build
WORKDIR /hub/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
COPY 图片/ /hub/图片/
RUN npm run build

FROM nginx:stable-alpine
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /hub/frontend/dist /usr/share/nginx/html
COPY --from=build /hub/frontend/src/components/ui/button/LICENSE /usr/share/nginx/html/shadcn-vue-LICENSE.txt
COPY --from=build /hub/frontend/node_modules/swagger-ui-dist/swagger-ui-bundle.js.LICENSE.txt /usr/share/nginx/html/assets/
COPY --from=build /hub/frontend/node_modules/echarts/NOTICE /usr/share/nginx/html/echarts-NOTICE.txt
COPY --from=build /hub/frontend/node_modules/swagger-ui-dist/NOTICE /usr/share/nginx/html/swagger-ui-NOTICE.txt
