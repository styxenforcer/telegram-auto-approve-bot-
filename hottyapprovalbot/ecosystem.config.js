module.exports = {
  apps: [
    {
      name: "hottyapprovalbot",
      script: "main.py",
      interpreter: "python3",
      cwd: __dirname,
      autorestart: true,
      watch: false,
      max_restarts: 50,
      restart_delay: 3000,
      // Restart if memory usage balloons (Termux devices are memory constrained)
      max_memory_restart: "300M",
      env: {
        PYTHONUNBUFFERED: "1",
      },
      out_file: "./logs/pm2-out.log",
      error_file: "./logs/pm2-error.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss",
      merge_logs: true,
    },
  ],
};
