var CANONICAL_HOST = "${domain_name}";

function querySuffix(querystring) {
  var parts = [];
  for (var key in querystring) {
    var entry = querystring[key];
    var values = entry.multiValue ? entry.multiValue : [entry];
    for (var i = 0; i < values.length; i++) {
      parts.push(values[i].value === "" ? key : key + "=" + values[i].value);
    }
  }
  return parts.length ? "?" + parts.join("&") : "";
}

function redirect(location) {
  return {
    statusCode: 301,
    statusDescription: "Moved Permanently",
    headers: { location: { value: location } },
  };
}

function canonical(path, querystring) {
  return "https://" + CANONICAL_HOST + path + querySuffix(querystring);
}

function handler(event) {
  var request = event.request;
  var uri = request.uri;
  var host = request.headers.host ? request.headers.host.value : CANONICAL_HOST;

  if (host !== CANONICAL_HOST) {
    return redirect(canonical(uri, request.querystring));
  }

  if (uri.endsWith("/")) {
    request.uri = uri + "index.html";
    return request;
  }

  var last = uri.substring(uri.lastIndexOf("/") + 1);
  if (last.indexOf(".") === -1) {
    return redirect(canonical(uri + "/", request.querystring));
  }

  return request;
}
