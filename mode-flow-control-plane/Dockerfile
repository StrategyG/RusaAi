FROM python:3.12-slim
WORKDIR /app
COPY control_plane.py device.html ./
ENV PORT=8787
EXPOSE 8787
CMD ["python3", "control_plane.py"]
