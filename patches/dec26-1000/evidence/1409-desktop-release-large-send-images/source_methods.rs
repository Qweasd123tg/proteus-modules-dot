    pub fn send_old(&self, request: &SendRequest) -> Result<Value> {
        let path = "/send-async";
        let response = self.command_response_old(path, None, request, None)?;
        proteus_client_common::response::required_command_value(response)
            .map_err(|error| anyhow!("{path}: {error}"))
    }

    fn command_response_old<B: Serialize>(
        &self,
        path: &str,
        session_dir: Option<&Path>,
        body: &B,
        timeout: Option<Duration>,
    ) -> Result<StdioOutput> {
        let _trace = crate::startup_trace::span(path);
        let mut request = self
            .agent
            .post(format!("{}{path}", self.origin))
            .header("Authorization", format!("Bearer {}", self.token));
        if let Some(dir) = session_dir {
            request = request.query("session_dir", dir.to_string_lossy());
        }
        if let Some(timeout) = timeout {
            request = request.config().timeout_global(Some(timeout)).build();
        }
        let response = request.send_json(body)?;
        let status = response.status();
        let text = response.into_body().into_with_config().read_to_string()?;
        serde_json::from_str(&text).map_err(|_| anyhow!("POST {path} failed with {status}: {text}"))
    }
    pub fn send(&self, request: &SendRequest) -> Result<Value> {
        let path = "/send-async";
        let response = self.command_response(path, None, request, None)?;
        proteus_client_common::response::required_command_value(response)
            .map_err(|error| anyhow!("{path}: {error}"))
    }

    /// Release a large temporary base64 copy only after building the exact
    /// HTTP body. Keep the ordinary small-send path; the caller still has its
    /// original draft for recovery if applicable.
    pub(crate) fn send_releasing_large_images(&self, request: &mut SendRequest) -> Result<Value> {
        if request
            .images
            .iter()
            .map(|image| image.data.len())
            .sum::<usize>()
            < 256 * 1024
        {
            return self.send(request);
        }
        let path = "/send-async";
        let response = self.command_response_with(path, None, None, |builder| {
            let body = ureq::SendBody::from_json(request)?;
            request.images = Vec::new();
            builder.send(body)
        })?;
        proteus_client_common::response::required_command_value(response)
            .map_err(|error| anyhow!("{path}: {error}"))
    }

    fn command_response<B: Serialize>(
        &self,
        path: &str,
        session_dir: Option<&Path>,
        body: &B,
        timeout: Option<Duration>,
    ) -> Result<StdioOutput> {
        self.command_response_with(path, session_dir, timeout, |request| request.send_json(body))
    }

    fn command_response_with(
        &self,
        path: &str,
        session_dir: Option<&Path>,
        timeout: Option<Duration>,
        send: impl FnOnce(
            ureq::RequestBuilder<ureq::typestate::WithBody>,
        ) -> std::result::Result<ureq::http::Response<ureq::Body>, ureq::Error>,
    ) -> Result<StdioOutput> {
        let _trace = crate::startup_trace::span(path);
        let mut request = self
            .agent
            .post(format!("{}{path}", self.origin))
            .header("Authorization", format!("Bearer {}", self.token));
        if let Some(dir) = session_dir {
            request = request.query("session_dir", dir.to_string_lossy());
        }
        if let Some(timeout) = timeout {
            request = request.config().timeout_global(Some(timeout)).build();
        }
        let response = send(request)?;
        let status = response.status();
        let text = response.into_body().into_with_config().read_to_string()?;
        serde_json::from_str(&text).map_err(|_| anyhow!("POST {path} failed with {status}: {text}"))
    }