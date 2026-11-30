package foldcraft;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class WebTransfer {
    private static final int MAX_BYTES = 1024 * 1024;
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    byte[] redeem(String baseUrl, String code) throws IOException, InterruptedException {
        URI endpoint = URI.create(baseUrl.strip().replaceAll("/+$", "") + "/api/transfer/redeem");
        var request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString("{\"code\":\"" + code + "\"}"))
                .build();
        var response = client.send(request, info -> {
            long length = info.headers().firstValueAsLong("Content-Length").orElse(-1);
            if (info.statusCode() != 200 || length <= 0 || length > MAX_BYTES) {
                return HttpResponse.BodySubscribers.replacing(new byte[0]);
            }
            return HttpResponse.BodySubscribers.ofByteArray();
        });
        if (response.statusCode() == 404) throw new IOException("사용했거나 만료된 코드입니다.");
        if (response.statusCode() != 200 || response.body().length == 0 || response.body().length > MAX_BYTES) {
            throw new IOException("웹 서버에서 설계도를 받지 못했습니다.");
        }
        return response.body();
    }
}
