FROM nginx:alpine

RUN rm /etc/nginx/conf.d/default.conf

COPY nginx.conf /etc/nginx/conf.d/nginx.conf

EXPOSE 7894

CMD ["nginx", "-g", "daemon off;"]
