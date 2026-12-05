// www.dreamingages.com -> https://dreamingages.com (same path and query), as GitHub Pages did. 301.
export default {
  fetch(req) {
    const u = new URL(req.url);
    return Response.redirect("https://dreamingages.com" + u.pathname + u.search, 301);
  },
};
