/* RepairFair live dashboard: fetches anonymised CSVs from powerbi/data/ and renders interactive views */
(function () {
  "use strict";

  var ERROR_MESSAGE = "The live dashboard needs the site to be served over http. Download the .pbix instead.";
  var FILTER_TABS = {
    "tab-overview": true,
    "tab-wrong": true,
    "tab-market": true
  };
  var JOB_LABELS = {
    inspection: "Inspection",
    repair: "Repair",
    service: "Service",
    unclear: "Unclear",
    other: "Other"
  };
  var JOB_ORDER = ["inspection", "repair", "service", "unclear", "other"];
  var DEFAULT_WEIGHTS = {
    pain: 0.35,
    crowding: 0.20,
    targets: 0.20,
    walkable: 0.25
  };

  var state = {
    tab: "tab-overview",
    region: "all",
    year: "all",
    half: "all",
    job: "all",
    revShare: 0.05,
    weights: {
      pain: DEFAULT_WEIGHTS.pain,
      crowding: DEFAULT_WEIGHTS.crowding,
      targets: DEFAULT_WEIGHTS.targets,
      walkable: DEFAULT_WEIGHTS.walkable
    },
    activeMonth: 1
  };

  var db = null;

  /* Simple CSV parser supporting quoted fields, escaped quotes and CRLF/LF */
  function parseCSV(text) {
    var clean = text.replace(/^\uFEFF/, "");
    var rows = [];
    var row = [];
    var field = "";
    var inQuotes = false;
    var i = 0;
    var len = clean.length;

    while (i < len) {
      var ch = clean.charAt(i);
      if (inQuotes) {
        if (ch === '"') {
          if (i + 1 < len && clean.charAt(i + 1) === '"') {
            field += '"';
            i += 2;
            continue;
          }
          inQuotes = false;
          i += 1;
          continue;
        }
        field += ch;
        i += 1;
        continue;
      }
      if (ch === '"') {
        inQuotes = true;
        i += 1;
        continue;
      }
      if (ch === ",") {
        row.push(field);
        field = "";
        i += 1;
        continue;
      }
      if (ch === "\r" || ch === "\n") {
        row.push(field);
        field = "";
        if (row.length > 1 || row[0] !== "") {
          rows.push(row);
        }
        row = [];
        if (ch === "\r" && i + 1 < len && clean.charAt(i + 1) === "\n") {
          i += 2;
        } else {
          i += 1;
        }
        continue;
      }
      field += ch;
      i += 1;
    }

    if (field !== "" || row.length > 0) {
      row.push(field);
      if (row.length > 1 || row[0] !== "") {
        rows.push(row);
      }
    }

    if (rows.length < 2) return [];
    var headers = rows[0].map(function (h) {
      return h.trim();
    });
    var out = [];
    for (var r = 1; r < rows.length; r += 1) {
      var obj = {};
      for (var c = 0; c < headers.length; c += 1) {
        obj[headers[c]] = c < rows[r].length ? rows[r][c].trim() : "";
      }
      out.push(obj);
    }
    return out;
  }

  function fetchCSV(file) {
    return fetch("powerbi/data/" + file).then(function (res) {
      if (!res.ok) {
        throw new Error("HTTP " + res.status + " for " + file);
      }
      return res.text();
    }).then(parseCSV);
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtInt(n) {
    return Math.round(n).toLocaleString("en-AU");
  }

  function fmtPct(ratio) {
    return (ratio * 100).toFixed(1) + "%";
  }

  function fmtAudWhole(amount) {
    return "$" + Math.round(amount).toLocaleString("en-AU");
  }

  function fmtAudCents(amount) {
    return "$" + Number(amount).toFixed(2);
  }

  function buildIndex(raw) {
    var yearFrom2022 = {};
    raw.dimYear.forEach(function (r) {
      yearFrom2022[r.year] = Number(r.from_2022_on);
    });

    var workshopByKey = {};
    var workshops = raw.dimWorkshop.map(function (r) {
      var obj = {
        workshop_key: r.workshop_key,
        region: r.region,
        sample_half: r.sample_half,
        rating_band: r.rating_band,
        rating_band_order: Number(r.rating_band_order),
        has_a_or_d: Number(r.has_a_or_d)
      };
      workshopByKey[obj.workshop_key] = obj;
      return obj;
    });

    var regionByName = {};
    var regions = raw.dimRegion.map(function (r) {
      var obj = {
        region: r.region,
        workshops_found: Number(r.workshops_found),
        independents: Number(r.independents),
        light_vehicles: Number(r.light_vehicles),
        vehicles_per_listed_workshop: Number(r.vehicles_per_listed_workshop),
        median_others_within_2km: Number(r.median_others_within_2km),
        sampled_workshops: Number(r.sampled_workshops),
        a_or_d_low: Number(r.a_or_d_low),
        a_or_d_high: Number(r.a_or_d_high)
      };
      regionByName[obj.region] = obj;
      return obj;
    });

    var topicsByReview = {};
    raw.bridgeTopic.forEach(function (r) {
      if (!topicsByReview[r.review_key]) {
        topicsByReview[r.review_key] = [];
      }
      topicsByReview[r.review_key].push(r.topic_code);
    });

    var itemByCode = {};
    var items = raw.dimItem.map(function (r) {
      var label = r.item_code === "unspecified" ? "Not said" : r.item;
      var obj = {
        item_code: r.item_code,
        item: label,
        photo_provable: Number(r.photo_provable)
      };
      itemByCode[obj.item_code] = obj;
      return obj;
    });

    var itemsByReview = {};
    raw.factItem.forEach(function (r) {
      if (!itemsByReview[r.review_key]) {
        itemsByReview[r.review_key] = [];
      }
      itemsByReview[r.review_key].push(r.item_code);
    });

    var reviews = raw.factReview.map(function (r) {
      return {
        review_key: r.review_key,
        workshop_key: r.workshop_key,
        region: r.region,
        sample_half: r.sample_half,
        year: r.year,
        from_2022_on: yearFrom2022[r.year],
        is_a: Number(r.is_a),
        is_d: Number(r.is_d),
        is_a_or_d: Number(r.is_a_or_d),
        is_b: Number(r.is_b),
        job_type: r.job_type,
        owner_replied: Number(r.owner_replied),
        owner_disputes: Number(r.owner_disputes),
        gemini_a_or_d: Number(r.gemini_a_or_d)
      };
    });

    var allRange = null;
    raw.ranges.forEach(function (r) {
      if (r.scope === "All reviews") {
        allRange = {
          low: Number(r.low_95),
          high: Number(r.high_95)
        };
      }
    });

    var regionScores = raw.regionScore.map(function (r) {
      return {
        region: r.region,
        pain_scaled: Number(r.pain_scaled),
        crowding_scaled: Number(r.crowding_scaled),
        targets_scaled: Number(r.targets_scaled),
        walkable_scaled: Number(r.walkable_scaled),
        top2_share: Number(r.top2_share)
      };
    });

    var setups = raw.setups.map(function (r) {
      return {
        setup: r.setup,
        messaging_per_quote: Number(r.messaging_per_quote),
        monthly_cost_to_serve: Number(r.monthly_cost_to_serve),
        margin_at_49: Number(r.margin_at_49),
        sort: Number(r.sort)
      };
    }).sort(function (a, b) {
      return a.sort - b.sort;
    });

    var priceTests = raw.priceTest.map(function (r) {
      return {
        price_label: r.price_label,
        price: Number(r.price),
        cost_to_serve: Number(r.cost_to_serve),
        margin: Number(r.margin),
        margin_share: Number(r.margin_share),
        payback_months: Number(r.payback_months),
        payback_months_cash: Number(r.payback_months_cash),
        sort: Number(r.sort)
      };
    }).sort(function (a, b) {
      return a.sort - b.sort;
    });

    var trendsSeason = raw.trendsSeason.map(function (r) {
      return {
        series: r.series,
        month_num: Number(r.month_num),
        month: r.month,
        search_index: Number(r.search_index)
      };
    });

    var trendsRelated = raw.trendsRelated.map(function (r) {
      return {
        query: r.query,
        score: Number(r.score),
        rank: Number(r.rank)
      };
    }).sort(function (a, b) {
      return a.rank - b.rank;
    });

    var trendsCompare = raw.trendsCompare.map(function (r) {
      return {
        comparison: r.comparison,
        term: r.term,
        share: Number(r.share),
        sort: Number(r.sort)
      };
    }).sort(function (a, b) {
      return a.sort - b.sort;
    });

    return {
      reviews: reviews,
      workshops: workshops,
      workshopByKey: workshopByKey,
      regions: regions,
      regionByName: regionByName,
      topics: raw.dimTopic,
      topicsByReview: topicsByReview,
      items: items,
      itemByCode: itemByCode,
      itemsByReview: itemsByReview,
      allRange: allRange,
      regionScores: regionScores,
      setups: setups,
      priceTests: priceTests,
      trendsSeason: trendsSeason,
      trendsRelated: trendsRelated,
      trendsCompare: trendsCompare
    };
  }

  function getFilteredReviews(includeJob) {
    return db.reviews.filter(function (r) {
      if (state.region !== "all" && r.region !== state.region) return false;
      if (state.half !== "all" && r.sample_half !== state.half) return false;
      if (state.year === "before2022" && r.from_2022_on !== 0) return false;
      if (state.year === "from2022" && r.from_2022_on !== 1) return false;
      if (includeJob && state.job !== "all" && r.job_type !== state.job) return false;
      return true;
    });
  }

  function renderKpis(el, items) {
    var html = items.map(function (item) {
      var valCls = item.small ? "dash-kpi-v dash-kpi-v--sm" : "dash-kpi-v";
      var noteHtml = item.note ? '<span class="dash-kpi-note">' + escapeHtml(item.note) + "</span>" : "";
      return (
        '<div class="dash-kpi">' +
          '<span class="dash-kpi-k">' + escapeHtml(item.label) + "</span>" +
          '<span class="' + valCls + '">' + escapeHtml(item.value) + "</span>" +
          noteHtml +
        "</div>"
      );
    }).join("");
    el.innerHTML = html;
  }

  function renderBarFigure(el, opts) {
    var rows = opts.rows || [];
    var maxVal = opts.maxVal;
    if (!maxVal || maxVal <= 0) {
      maxVal = rows.reduce(function (m, r) {
        return r.value > m ? r.value : m;
      }, 0) || 1;
    }

    var bodyHtml = "";
    if (!rows.length) {
      bodyHtml = '<p class="dash-empty">No matching reviews for the current filter selection.</p>';
    } else {
      var listCls = opts.wide ? "dash-bars dash-bars--wide" : "dash-bars";
      var summaryParts = rows.map(function (r) {
        return r.label + " " + r.display;
      });
      bodyHtml =
        '<ol class="' + listCls + '" aria-label="' + escapeHtml(opts.title + ": " + summaryParts.join(", ")) + '">' +
        rows.map(function (r) {
          var pct = Math.max(0, Math.min(100, (r.value / maxVal) * 100));
          var fillCls = r.muted ? "bar-fill bar-fill--muted" : "bar-fill";
          return (
            "<li>" +
              '<span class="bar-label">' + escapeHtml(r.label) + "</span>" +
              '<span class="bar-track" aria-hidden="true"><span class="' + fillCls + '" style="width:' + pct.toFixed(1) + '%;"></span></span>' +
              '<span class="bar-val">' + escapeHtml(r.display) + "</span>" +
            "</li>"
          );
        }).join("") +
        "</ol>";
    }

    var captionHtml = opts.caption ? "<figcaption>" + escapeHtml(opts.caption) + "</figcaption>" : "";
    el.innerHTML =
      "<h3>" + escapeHtml(opts.title) + "</h3>" +
      '<p class="dash-chart-sub">' + escapeHtml(opts.subtitle) + "</p>" +
      bodyHtml +
      captionHtml;
  }

  /* Tab 1: Overview */
  function renderOverview() {
    var rows = getFilteredReviews(false);
    var n = rows.length;
    var wsSet = {};
    var sumAD = 0;
    var sumA = 0;
    var sumD = 0;
    var sumB = 0;
    var agree = 0;

    rows.forEach(function (r) {
      wsSet[r.workshop_key] = true;
      sumAD += r.is_a_or_d;
      sumA += r.is_a;
      sumD += r.is_d;
      sumB += r.is_b;
      if (r.is_a_or_d === r.gemini_a_or_d) agree += 1;
    });

    var wsCount = Object.keys(wsSet).length;
    var noFilter = state.region === "all" && state.year === "all" && state.half === "all";
    var rangeText = noFilter && db.allRange
      ? fmtPct(db.allRange.low) + " to " + fmtPct(db.allRange.high)
      : "Range shown for all reviews only";

    renderKpis(document.getElementById("overview-kpis"), [
      { label: "Negative reviews coded", value: fmtInt(n) },
      { label: "Workshops", value: fmtInt(wsCount) },
      { label: "Above quote, no approval or not needed", value: n ? fmtPct(sumAD / n) : "0.0%" },
      { label: "Agreement between two AI coders", value: n ? fmtPct(agree / n) : "0.0%" },
      { label: "95% range", value: rangeText, small: !noFilter }
    ]);

    var codeRows = [
      { label: "D: Work felt not needed", value: n ? sumD / n : 0, display: n ? fmtPct(sumD / n) : "0.0%" },
      { label: "A: Above quote or no approval", value: n ? sumA / n : 0, display: n ? fmtPct(sumA / n) : "0.0%" },
      { label: "B: Pricing unclear", value: n ? sumB / n : 0, display: n ? fmtPct(sumB / n) : "0.0%", muted: true }
    ];
    var maxCode = codeRows.reduce(function (m, r) { return r.value > m ? r.value : m; }, 0.25);

    renderBarFigure(document.getElementById("chart-overview-codes"), {
      title: "Bill and approval codes",
      subtitle: "Share of filtered negative reviews with each code. A review can have both A and D. B is lighter because it is not counted in the headline share.",
      maxVal: maxCode,
      wide: true,
      rows: codeRows
    });

    var topicCounts = {};
    db.topics.forEach(function (t) {
      topicCounts[t.topic_code] = 0;
    });
    rows.forEach(function (r) {
      var list = db.topicsByReview[r.review_key];
      if (!list) return;
      var seen = {};
      list.forEach(function (code) {
        if (!seen[code] && Object.prototype.hasOwnProperty.call(topicCounts, code)) {
          seen[code] = true;
          topicCounts[code] += 1;
        }
      });
    });

    var topicRows = db.topics.map(function (t) {
      var share = n ? topicCounts[t.topic_code] / n : 0;
      return {
        label: t.topic,
        value: share,
        display: fmtPct(share)
      };
    }).sort(function (a, b) {
      return b.value - a.value;
    });

    var maxTopic = topicRows.reduce(function (m, r) { return r.value > m ? r.value : m; }, 0.5);

    renderBarFigure(document.getElementById("chart-overview-topics"), {
      title: "Topics raised in negative reviews",
      subtitle: "Share of filtered negative reviews mentioning each topic.",
      maxVal: maxTopic,
      rows: topicRows,
      caption: "A review can mention more than one topic, so the bars add to more than 100%."
    });
  }

  /* Tab 2: Where it goes wrong */
  function renderWrong() {
    var rows = getFilteredReviews(true);
    var adRows = [];
    var dTotal = 0;
    var dInsp = 0;
    var photoCount = 0;
    var jobCounts = {};
    JOB_ORDER.forEach(function (k) {
      jobCounts[k] = 0;
    });

    var itemReviewSets = {};
    db.items.forEach(function (it) {
      itemReviewSets[it.item_code] = {};
    });

    rows.forEach(function (r) {
      if (r.is_d === 1) {
        dTotal += 1;
        if (r.job_type === "inspection") dInsp += 1;
      }
      if (r.is_a_or_d === 1) {
        adRows.push(r);
        if (Object.prototype.hasOwnProperty.call(jobCounts, r.job_type)) {
          jobCounts[r.job_type] += 1;
        }
        var codes = db.itemsByReview[r.review_key] || [];
        var provable = false;
        codes.forEach(function (code) {
          if (itemReviewSets[code]) {
            itemReviewSets[code][r.review_key] = true;
          }
          if (db.itemByCode[code] && db.itemByCode[code].photo_provable === 1) {
            provable = true;
          }
        });
        if (provable) photoCount += 1;
      }
    });

    var adCount = adRows.length;
    renderKpis(document.getElementById("wrong-kpis"), [
      { label: "A or D reviews", value: fmtInt(adCount) },
      { label: "D from inspections", value: dTotal ? fmtPct(dInsp / dTotal) : "0.0%" },
      { label: "Photo provable share", value: adCount ? fmtPct(photoCount / adCount) : "0.0%" }
    ]);

    var jobRows = JOB_ORDER.map(function (k) {
      return {
        label: JOB_LABELS[k],
        value: jobCounts[k],
        display: fmtInt(jobCounts[k])
      };
    }).sort(function (a, b) {
      return b.value - a.value;
    });

    renderBarFigure(document.getElementById("chart-wrong-jobs"), {
      title: "A or D reviews by job type",
      subtitle: "Count of filtered A or D reviews in each job category.",
      rows: jobRows
    });

    var itemRows = db.items.map(function (it) {
      var distinctCount = Object.keys(itemReviewSets[it.item_code]).length;
      var share = adCount ? distinctCount / adCount : 0;
      return {
        label: it.item,
        value: share,
        display: fmtPct(share),
        count: distinctCount
      };
    }).filter(function (r) {
      return r.count > 0;
    }).sort(function (a, b) {
      if (b.value !== a.value) return b.value - a.value;
      return a.label.localeCompare(b.label);
    });

    renderBarFigure(document.getElementById("chart-wrong-items"), {
      title: "Disputed items in A or D reviews",
      subtitle: "Share of filtered A or D reviews naming each item (sorted descending).",
      wide: true,
      rows: itemRows,
      caption: "One review can name more than one item, so shares can add to more than 100%."
    });
  }

  /* Tab 3: Workshops and market */
  function renderMarket() {
    var rows = getFilteredReviews(false);
    var n = rows.length;
    var replied = 0;
    var disputes = 0;

    var byRegion = {};
    var byBand = {};

    rows.forEach(function (r) {
      replied += r.owner_replied;
      disputes += r.owner_disputes;

      if (!byRegion[r.region]) {
        byRegion[r.region] = { total: 0, ad: 0 };
      }
      byRegion[r.region].total += 1;
      byRegion[r.region].ad += r.is_a_or_d;

      var ws = db.workshopByKey[r.workshop_key];
      if (ws) {
        if (!byBand[ws.rating_band]) {
          byBand[ws.rating_band] = {
            band: ws.rating_band,
            order: ws.rating_band_order,
            total: 0,
            ad: 0
          };
        }
        byBand[ws.rating_band].total += 1;
        byBand[ws.rating_band].ad += r.is_a_or_d;
      }
    });

    /* 4.5+ workshops: filtered by region and sample half only */
    var topTotal = 0;
    var topWithAD = 0;
    db.workshops.forEach(function (w) {
      if (w.rating_band !== "4.5 and above") return;
      if (state.region !== "all" && w.region !== state.region) return;
      if (state.half !== "all" && w.sample_half !== state.half) return;
      topTotal += 1;
      if (w.has_a_or_d === 1) topWithAD += 1;
    });

    var activeRegions = db.regions.filter(function (reg) {
      return state.region === "all" || reg.region === state.region;
    }).sort(function (a, b) {
      return a.region.localeCompare(b.region);
    });

    var listedTotal = activeRegions.reduce(function (s, reg) {
      return s + reg.workshops_found;
    }, 0);

    renderKpis(document.getElementById("market-kpis"), [
      { label: "Rated 4.5+ with at least one", value: topWithAD + " of " + topTotal, note: "Year filter does not apply" },
      { label: "Workshops listed", value: fmtInt(listedTotal) },
      { label: "Owner reply rate", value: n ? fmtPct(replied / n) : "0.0%" },
      { label: "Owner disputes", value: fmtInt(disputes) }
    ]);

    renderRegionWhiskerChart(document.getElementById("chart-market-regions"), activeRegions, byRegion);

    var bandRows = Object.keys(byBand).map(function (k) {
      var b = byBand[k];
      var share = b.total ? b.ad / b.total : 0;
      return {
        label: b.band,
        order: b.order,
        value: share,
        display: fmtPct(share)
      };
    }).sort(function (a, b) {
      return a.order - b.order;
    });

    var maxBand = bandRows.reduce(function (m, r) { return r.value > m ? r.value : m; }, 0.4);

    renderBarFigure(document.getElementById("chart-market-ratings"), {
      title: "A or D share by workshop rating band",
      subtitle: "Filtered negative reviews joined to banded Google ratings.",
      maxVal: maxBand,
      rows: bandRows
    });

    renderMarketTable(document.getElementById("table-market-regions"), activeRegions);
  }

  function renderRegionWhiskerChart(el, activeRegions, byRegion) {
    var showWhiskers = state.year === "all" && state.half === "all";
    var data = activeRegions.map(function (reg) {
      var stats = byRegion[reg.region] || { total: 0, ad: 0 };
      var share = stats.total ? stats.ad / stats.total : 0;
      return {
        region: reg.region,
        share: share,
        total: stats.total,
        low: reg.a_or_d_low,
        high: reg.a_or_d_high
      };
    });

    var maxDomain = 0.45;
    data.forEach(function (d) {
      if (d.share > maxDomain) maxDomain = Math.ceil(d.share * 10) / 10;
      if (showWhiskers && d.high > maxDomain) maxDomain = Math.ceil(d.high * 10) / 10;
    });

    var rowH = 30;
    var padTop = 14;
    var padBottom = 26;
    var padLeft = 96;
    var padRight = 56;
    var svgW = 460;
    var plotW = svgW - padLeft - padRight;
    var svgH = padTop + data.length * rowH + padBottom;

    function xPos(val) {
      return padLeft + (val / maxDomain) * plotW;
    }

    var ticks = [0, 0.1, 0.2, 0.3, 0.4];
    if (maxDomain > 0.45) ticks.push(0.5);

    var gridSvg = ticks.map(function (t) {
      var x = xPos(t).toFixed(1);
      return (
        '<line x1="' + x + '" y1="' + padTop + '" x2="' + x + '" y2="' + (svgH - padBottom) + '" stroke="#c8d3ea" stroke-width="1"/>' +
        '<text x="' + x + '" y="' + (svgH - 8) + '" font-size="11.5" fill="#4b5a7d" text-anchor="middle">' + Math.round(t * 100) + "%</text>"
      );
    }).join("");

    var barsSvg = data.map(function (d, idx) {
      var cy = padTop + idx * rowH + rowH / 2;
      var barW = Math.max(0, xPos(d.share) - padLeft);
      var barY = cy - 8;
      var whiskerSvg = "";
      if (showWhiskers) {
        var x1 = xPos(d.low).toFixed(1);
        var x2 = xPos(d.high).toFixed(1);
        whiskerSvg =
          '<line x1="' + x1 + '" y1="' + cy + '" x2="' + x2 + '" y2="' + cy + '" stroke="#151b1e" stroke-width="2"/>' +
          '<line x1="' + x1 + '" y1="' + (cy - 5) + '" x2="' + x1 + '" y2="' + (cy + 5) + '" stroke="#151b1e" stroke-width="2"/>' +
          '<line x1="' + x2 + '" y1="' + (cy - 5) + '" x2="' + x2 + '" y2="' + (cy + 5) + '" stroke="#151b1e" stroke-width="2"/>';
      }
      return (
        "<g>" +
          '<text x="' + (padLeft - 8) + '" y="' + (cy + 4) + '" font-size="12.5" font-weight="500" fill="#151b1e" text-anchor="end">' + escapeHtml(d.region) + "</text>" +
          '<rect class="dash-svg-bar" x="' + padLeft + '" y="' + barY + '" width="' + barW.toFixed(1) + '" height="16" rx="1.5" fill="' + (showWhiskers ? "#8da2d6" : "#00319e") + '"/>' +
          whiskerSvg +
          '<text x="' + (svgW - padRight + 8) + '" y="' + (cy + 4) + '" font-size="12.5" font-weight="600" fill="#151b1e" text-anchor="start">' + fmtPct(d.share) + "</text>" +
        "</g>"
      );
    }).join("");

    var srRows = data.map(function (d) {
      var rangeCell = showWhiskers ? fmtPct(d.low) + " to " + fmtPct(d.high) : "Not shown";
      return "<tr><td>" + escapeHtml(d.region) + "</td><td>" + fmtPct(d.share) + "</td><td>" + rangeCell + "</td></tr>";
    }).join("");

    var subtitle = showWhiskers
      ? "Share of negative reviews in each region. The black line shows the 95% range."
      : "Share of negative reviews. 95% whiskers are shown only when year and sample half are at their defaults.";

    el.innerHTML =
      "<h3>A or D share by region</h3>" +
      '<p class="dash-chart-sub">' + escapeHtml(subtitle) + "</p>" +
      '<svg viewBox="0 0 ' + svgW + " " + svgH + '" role="img" aria-label="A or D share by region">' +
        gridSvg +
        barsSvg +
      "</svg>" +
      '<div class="sr-only"><table><caption>A or D share by region</caption><thead><tr><th>Region</th><th>A or D share</th><th>95% range</th></tr></thead><tbody>' +
      srRows +
      "</tbody></table></div>";
  }

  function renderMarketTable(el, activeRegions) {
    var rowsHtml = activeRegions.map(function (reg) {
      return (
        "<tr>" +
          "<td>" + escapeHtml(reg.region) + "</td>" +
          '<td class="num-col">' + fmtInt(reg.workshops_found) + "</td>" +
          '<td class="num-col">' + fmtInt(reg.independents) + "</td>" +
          '<td class="num-col">' + fmtInt(reg.vehicles_per_listed_workshop) + "</td>" +
          '<td class="num-col">' + fmtInt(reg.median_others_within_2km) + "</td>" +
        "</tr>"
      );
    }).join("");

    el.innerHTML =
      '<table class="data-table">' +
        "<thead><tr>" +
          '<th scope="col">Region</th>' +
          '<th scope="col" class="num-col">Workshops listed</th>' +
          '<th scope="col" class="num-col">Independents</th>' +
          '<th scope="col" class="num-col">Vehicles per listed workshop</th>' +
          '<th scope="col" class="num-col">Median other workshops within 2 km</th>' +
        "</tr></thead>" +
        "<tbody>" + rowsHtml + "</tbody>" +
      "</table>";
  }

  /* Tab 4: What it means for RepairFair */
  function renderRepairFair() {
    var totalListed = db.regions.reduce(function (s, r) {
      return s + r.workshops_found;
    }, 0);
    var paying = Math.round(totalListed * state.revShare);
    var annual = paying * 49 * 12;

    renderKpis(document.getElementById("rev-kpis"), [
      { label: "Paying workshops", value: fmtInt(paying), note: Math.round(state.revShare * 100) + "% of " + fmtInt(totalListed) + " listed" },
      { label: "Monthly price (Pro, planned)", value: "$49", note: "Per workshop, ex GST" },
      { label: "Illustrative annual revenue", value: fmtAudWhole(annual), note: "Illustrative, not a forecast" }
    ]);
  }

  /* Tab 5: Where to start */
  function renderStartTop2() {
    var sorted = db.regionScores.slice().sort(function (a, b) {
      return b.top2_share - a.top2_share;
    });

    renderBarFigure(document.getElementById("chart-start-top2"), {
      title: "Share of 286 weightings in the top two",
      subtitle: "How often each region finishes first or second across 286 weightings.",
      maxVal: 1,
      rows: sorted.map(function (r) {
        return {
          label: r.region,
          value: r.top2_share,
          display: fmtPct(r.top2_share)
        };
      }),
      caption: "The top-two share is fixed and comes from model/region_score.py."
    });
  }

  function renderStartStacked() {
    var w = state.weights;
    var sumW = w.pain + w.crowding + w.targets + w.walkable;
    document.getElementById("weights-sum").textContent = sumW.toFixed(2);
    document.getElementById("w-pain-val").textContent = w.pain.toFixed(2);
    document.getElementById("w-crowding-val").textContent = w.crowding.toFixed(2);
    document.getElementById("w-targets-val").textContent = w.targets.toFixed(2);
    document.getElementById("w-walkable-val").textContent = w.walkable.toFixed(2);

    var scored = db.regionScores.map(function (r) {
      var p1 = w.pain * r.pain_scaled;
      var p2 = w.crowding * r.crowding_scaled;
      var p3 = w.targets * r.targets_scaled;
      var p4 = w.walkable * r.walkable_scaled;
      return {
        region: r.region,
        p1: p1,
        p2: p2,
        p3: p3,
        p4: p4,
        score: p1 + p2 + p3 + p4
      };
    }).sort(function (a, b) {
      if (Math.abs(b.score - a.score) > 1e-9) return b.score - a.score;
      return a.region.localeCompare(b.region);
    });

    var maxScore = scored.reduce(function (m, r) {
      return r.score > m ? r.score : m;
    }, 0);
    var scaleMax = Math.max(1, maxScore);

    var listHtml = scored.map(function (r, idx) {
      var w1 = ((r.p1 / scaleMax) * 100).toFixed(2);
      var w2 = ((r.p2 / scaleMax) * 100).toFixed(2);
      var w3 = ((r.p3 / scaleMax) * 100).toFixed(2);
      var w4 = ((r.p4 / scaleMax) * 100).toFixed(2);
      return (
        "<li>" +
          '<span class="dash-rank">#' + (idx + 1) + "</span>" +
          '<span class="bar-label">' + escapeHtml(r.region) + "</span>" +
          '<span class="dash-stacked-track" aria-hidden="true">' +
            [["pain", w1], ["crowding", w2], ["targets", w3], ["walkable", w4]].filter(function (seg) {
              return Number(seg[1]) > 0;
            }).map(function (seg) {
              return '<span class="dash-seg dash-seg--' + seg[0] + '" style="width:' + seg[1] + '%;"></span>';
            }).join("") +
          "</span>" +
          '<span class="bar-val">' + r.score.toFixed(3) + "</span>" +
        "</li>"
      );
    }).join("");

    var srRows = scored.map(function (r, idx) {
      return (
        "<tr><td>" + (idx + 1) + "</td><td>" + escapeHtml(r.region) + "</td>" +
        "<td>" + r.p1.toFixed(3) + "</td><td>" + r.p2.toFixed(3) + "</td>" +
        "<td>" + r.p3.toFixed(3) + "</td><td>" + r.p4.toFixed(3) + "</td>" +
        "<td>" + r.score.toFixed(3) + "</td></tr>"
      );
    }).join("");

    var el = document.getElementById("chart-start-stacked");
    el.innerHTML =
      "<h3>Live region ranking by weighted score</h3>" +
      '<p class="dash-chart-sub">Stacked bar of the four weighted parts. Default weights: complaint share 0.35, crowding 0.20, independents 0.20, walkability 0.25.</p>' +
      '<ul class="dash-legend" aria-hidden="true">' +
        '<li><span class="dash-swatch dash-seg--pain"></span>Complaint share</li>' +
        '<li><span class="dash-swatch dash-seg--crowding"></span>Crowding</li>' +
        '<li><span class="dash-swatch dash-seg--targets"></span>Independents</li>' +
        '<li><span class="dash-swatch dash-seg--walkable"></span>Walkability</li>' +
      "</ul>" +
      '<ol class="dash-stacked">' + listHtml + "</ol>" +
      '<div class="sr-only"><table><caption>Live region ranking by weighted score</caption><thead><tr><th>Rank</th><th>Region</th><th>Complaint share</th><th>Crowding</th><th>Independents</th><th>Walkability</th><th>Total score</th></tr></thead><tbody>' +
      srRows +
      "</tbody></table></div>";
  }

  /* Tab 6: Price and messaging */
  function renderPrice() {
    var phoneSetup = db.setups[db.setups.length - 1];
    var textSetup = db.setups[0];
    var plan49 = db.priceTests.filter(function (p) {
      return p.price === 49;
    })[0] || db.priceTests[0];

    renderKpis(document.getElementById("price-kpis"), [
      { label: "Cost to serve (phone set-up)", value: fmtAudCents(phoneSetup.monthly_cost_to_serve), note: "vs " + fmtAudCents(textSetup.monthly_cost_to_serve) + " all text" },
      { label: "Monthly margin at $49", value: fmtAudCents(plan49.margin), note: fmtPct(plan49.margin_share) + " of price" },
      { label: "Payback at $49 (with founder time)", value: plan49.payback_months.toFixed(1) + " mo" },
      { label: "Cash payback at $49", value: plan49.payback_months_cash.toFixed(1) + " mo" }
    ]);

    renderBarFigure(document.getElementById("chart-price-setups"), {
      title: "Monthly cost to serve by set-up",
      subtitle: "Estimated monthly messaging and platform cost for a busy Pro shop. The darker bar is the set-up the plan uses.",
      wide: true,
      rows: db.setups.map(function (s, idx) {
        return {
          label: s.setup,
          value: s.monthly_cost_to_serve,
          display: fmtAudCents(s.monthly_cost_to_serve),
          muted: idx < db.setups.length - 1
        };
      })
    });

    renderBarFigure(document.getElementById("chart-price-margin"), {
      title: "Monthly margin by price",
      subtitle: "Price minus $6.86 cost to serve and payment fees (phone set-up).",
      rows: db.priceTests.map(function (p) {
        return {
          label: p.price_label + " a month",
          value: p.margin,
          display: fmtAudCents(p.margin)
        };
      })
    });

    renderBarFigure(document.getElementById("chart-price-payback"), {
      title: "Months to pay back the cost to win one workshop",
      subtitle: "Includes founder time. Cash-only payback is shown in brackets.",
      wide: true,
      rows: db.priceTests.map(function (p) {
        return {
          label: p.price_label + " a month",
          value: p.payback_months,
          display: p.payback_months.toFixed(1) + " mo (" + p.payback_months_cash.toFixed(1) + " cash)"
        };
      })
    });
  }

  /* Tab 7: What people search for */
  function renderSearch() {
    renderSeasonChart(document.getElementById("chart-search-season"));

    renderBarFigure(document.getElementById("chart-search-related"), {
      title: 'Top related searches for "mechanic"',
      subtitle: "Google Trends relative score (100 = top related query).",
      maxVal: 100,
      wide: true,
      rows: db.trendsRelated.map(function (r) {
        return {
          label: r.query,
          value: r.score,
          display: fmtInt(r.score)
        };
      })
    });

    var driverRows = db.trendsCompare.filter(function (r) {
      return r.comparison === "drivers";
    });
    renderBarFigure(document.getElementById("chart-search-drivers"), {
      title: "Driver searches: mechanic vs complaints",
      subtitle: "Relative share within the comparison set (Google Trends, AU).",
      maxVal: 1,
      wide: true,
      rows: driverRows.map(function (r) {
        return {
          label: r.term,
          value: r.share,
          display: fmtPct(r.share)
        };
      })
    });

    var ownerRows = db.trendsCompare.filter(function (r) {
      return r.comparison === "owners";
    });
    renderBarFigure(document.getElementById("chart-search-owners"), {
      title: "Owner searches: mechanic vs software",
      subtitle: "Relative share within the comparison set (Google Trends, AU).",
      maxVal: 1,
      wide: true,
      rows: ownerRows.map(function (r) {
        return {
          label: r.term,
          value: r.share,
          display: fmtPct(r.share)
        };
      })
    });
  }

  function renderSeasonChart(el) {
    var seriesMeta = [
      /* Four hues checked for colour-blind separation; dashes are the second cue */
      { key: "mechanic", label: "mechanic", color: "#1f4fc4", dash: "" },
      { key: "car service", label: "car service", color: "#e8702a", dash: "7 4" },
      { key: "rego check", label: "rego check", color: "#0a9c8c", dash: "2 4" },
      { key: "tyres", label: "tyres", color: "#b8399b", dash: "12 4 2 4" }
    ];

    var bySeries = {};
    var months = [];
    db.trendsSeason.forEach(function (r) {
      if (!bySeries[r.series]) bySeries[r.series] = {};
      bySeries[r.series][r.month_num] = r.search_index;
      if (!months[r.month_num - 1]) {
        months[r.month_num - 1] = { num: r.month_num, label: r.month };
      }
    });

    var svgW = 680;
    var svgH = 240;
    var padLeft = 44;
    var padRight = 92;
    var padTop = 14;
    var padBottom = 30;
    var plotW = svgW - padLeft - padRight;
    var plotH = svgH - padTop - padBottom;
    var yMin = 88;
    var yMax = 112;

    function xPos(monthNum) {
      return padLeft + ((monthNum - 1) / 11) * plotW;
    }

    function yPos(val) {
      return padTop + ((yMax - val) / (yMax - yMin)) * plotH;
    }

    var yTicks = [90, 95, 100, 105, 110];
    var gridSvg = yTicks.map(function (t) {
      var y = yPos(t).toFixed(1);
      var stroke = t === 100 ? "#9fb2db" : "#dfe5ee";
      var dash = t === 100 ? ' stroke-dasharray="4 3"' : "";
      return (
        '<line x1="' + padLeft + '" y1="' + y + '" x2="' + (svgW - padRight) + '" y2="' + y + '" stroke="' + stroke + '" stroke-width="1"' + dash + "/>" +
        '<text x="' + (padLeft - 8) + '" y="' + (Number(y) + 4) + '" font-size="11.5" fill="#4b5a7d" text-anchor="end">' + t + "</text>"
      );
    }).join("");

    var xLabelsSvg = months.map(function (m) {
      var x = xPos(m.num).toFixed(1);
      return '<text x="' + x + '" y="' + (svgH - 8) + '" font-size="11.5" fill="#4b5a7d" text-anchor="middle">' + escapeHtml(m.label) + "</text>";
    }).join("");

    var linesSvg = seriesMeta.map(function (s) {
      var pts = months.map(function (m) {
        var val = bySeries[s.key][m.num];
        return xPos(m.num).toFixed(1) + "," + yPos(val).toFixed(1);
      }).join(" ");
      var dashAttr = s.dash ? ' stroke-dasharray="' + s.dash + '"' : "";
      return '<polyline fill="none" stroke="' + s.color + '" stroke-width="2" stroke-linejoin="round"' + dashAttr + ' points="' + pts + '"/>';
    }).join("");

    /* Name each line at its December end, nudged apart so labels never overlap */
    var lastMonth = months[months.length - 1].num;
    var ends = seriesMeta.map(function (s) {
      return { s: s, y: yPos(bySeries[s.key][lastMonth]) };
    }).sort(function (a, b) { return a.y - b.y; });
    for (var i = 1; i < ends.length; i++) {
      if (ends[i].y - ends[i - 1].y < 14) ends[i].y = ends[i - 1].y + 14;
    }
    var overflow = ends[ends.length - 1].y - (svgH - padBottom);
    if (overflow > 0) ends.forEach(function (e) { e.y -= overflow; });
    var endLabelsSvg = ends.map(function (e) {
      return '<text x="' + (xPos(lastMonth) + 10).toFixed(1) + '" y="' + (e.y + 4).toFixed(1) + '" font-size="12" font-weight="600" fill="#151b1e">' + escapeHtml(e.s.label) + "</text>";
    }).join("");

    var colW = plotW / 11;
    var hitsSvg = months.map(function (m) {
      var cx = xPos(m.num);
      var rx = Math.max(padLeft, cx - colW / 2);
      var rw = Math.min(svgW - padRight, cx + colW / 2) - rx;
      var summary = m.label + ": " + seriesMeta.map(function (s) {
        return s.label + " " + bySeries[s.key][m.num];
      }).join(", ");
      var activeCls = m.num === state.activeMonth ? "dash-svg-hit is-active" : "dash-svg-hit";
      var dots = seriesMeta.map(function (s) {
        var cy = yPos(bySeries[s.key][m.num]).toFixed(1);
        return '<circle cx="' + cx.toFixed(1) + '" cy="' + cy + '" r="4" fill="' + s.color + '" stroke="#ffffff" stroke-width="2"/>';
      }).join("");
      return (
        '<g class="' + activeCls + '" data-month="' + m.num + '" tabindex="0" role="button" aria-label="' + escapeHtml(summary) + '">' +
          '<line class="dash-svg-guide" x1="' + cx.toFixed(1) + '" y1="' + padTop + '" x2="' + cx.toFixed(1) + '" y2="' + (svgH - padBottom) + '" stroke="#01a8ff" stroke-width="2" stroke-opacity="0"/>' +
          dots +
          '<rect x="' + rx.toFixed(1) + '" y="' + padTop + '" width="' + rw.toFixed(1) + '" height="' + plotH + '" fill="transparent"/>' +
        "</g>"
      );
    }).join("");

    var legendHtml = seriesMeta.map(function (s) {
      var dashAttr = s.dash ? ' stroke-dasharray="' + s.dash + '"' : "";
      return (
        '<li><svg width="24" height="10" aria-hidden="true"><line x1="0" y1="5" x2="24" y2="5" stroke="' + s.color + '" stroke-width="2.5"' + dashAttr + "/></svg>" +
        escapeHtml(s.label) + "</li>"
      );
    }).join("");

    var srRows = months.map(function (m) {
      return (
        "<tr><td>" + escapeHtml(m.label) + "</td>" +
        seriesMeta.map(function (s) {
          return "<td>" + bySeries[s.key][m.num] + "</td>";
        }).join("") +
        "</tr>"
      );
    }).join("");

    el.innerHTML =
      "<h3>Monthly search index across the year</h3>" +
      '<p class="dash-chart-sub">Four Google Trends series, Jan to Dec, where 100 is the series average. Hover or focus a month to see the values.</p>' +
      '<ul class="dash-legend" aria-hidden="true">' + legendHtml + "</ul>" +
      '<div class="dash-season-scroll"><svg viewBox="0 0 ' + svgW + " " + svgH + '" role="img" aria-label="Monthly search index for mechanic, car service, rego check and tyres from Jan to Dec">' +
        gridSvg +
        xLabelsSvg +
        linesSvg +
        endLabelsSvg +
        hitsSvg +
      "</svg></div>" +
      '<div class="dash-season-readout" id="season-readout" aria-live="polite"></div>' +
      '<div class="sr-only"><table><caption>Monthly search index by series</caption><thead><tr><th>Month</th><th>mechanic</th><th>car service</th><th>rego check</th><th>tyres</th></tr></thead><tbody>' +
      srRows +
      "</tbody></table></div>";

    function updateReadout(monthNum) {
      state.activeMonth = monthNum;
      var mObj = months[monthNum - 1];
      var readout = el.querySelector("#season-readout");
      if (readout && mObj) {
        readout.innerHTML =
          "<strong>" + escapeHtml(mObj.label) + "</strong>" +
          seriesMeta.map(function (s) {
            return '<span><svg width="18" height="8" aria-hidden="true"><line x1="0" y1="4" x2="18" y2="4" stroke="' + s.color + '" stroke-width="2"' + (s.dash ? ' stroke-dasharray="' + s.dash + '"' : "") + "/></svg> " + escapeHtml(s.label) + ": <strong>" + bySeries[s.key][monthNum] + "</strong></span>";
          }).join("");
      }
      var hits = el.querySelectorAll(".dash-svg-hit");
      hits.forEach(function (g) {
        g.classList.toggle("is-active", Number(g.getAttribute("data-month")) === monthNum);
      });
    }

    var hits = el.querySelectorAll(".dash-svg-hit");
    hits.forEach(function (g) {
      var mNum = Number(g.getAttribute("data-month"));
      g.addEventListener("mouseenter", function () {
        updateReadout(mNum);
      });
      g.addEventListener("focus", function () {
        updateReadout(mNum);
      });
      g.addEventListener("click", function () {
        updateReadout(mNum);
      });
    });

    updateReadout(state.activeMonth);
  }

  function renderFilteredTabs() {
    renderOverview();
    renderWrong();
    renderMarket();
  }

  function updateFilterBarVisibility() {
    var filtersEl = document.getElementById("dash-filters");
    var jobWrap = document.getElementById("filter-job-wrap");
    var showFilters = Boolean(FILTER_TABS[state.tab]);
    filtersEl.hidden = !showFilters;
    jobWrap.hidden = state.tab !== "tab-wrong";
  }

  function initTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.dash-tabs [role="tab"]'));
    var panels = Array.prototype.slice.call(document.querySelectorAll('.dash-panel[role="tabpanel"]'));

    function activateTab(tabEl, moveFocus) {
      state.tab = tabEl.id;
      tabs.forEach(function (t) {
        var isSel = t === tabEl;
        t.setAttribute("aria-selected", String(isSel));
        t.setAttribute("tabindex", isSel ? "0" : "-1");
      });
      panels.forEach(function (p) {
        p.hidden = p.id !== tabEl.getAttribute("aria-controls");
      });
      updateFilterBarVisibility();
      if (moveFocus) tabEl.focus();
    }

    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activateTab(tab, false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = null;
        if (ev.key === "ArrowRight") nextIdx = (idx + 1) % tabs.length;
        else if (ev.key === "ArrowLeft") nextIdx = (idx - 1 + tabs.length) % tabs.length;
        else if (ev.key === "Home") nextIdx = 0;
        else if (ev.key === "End") nextIdx = tabs.length - 1;
        if (nextIdx !== null) {
          ev.preventDefault();
          activateTab(tabs[nextIdx], true);
        }
      });
    });

    updateFilterBarVisibility();
  }

  function initControls() {
    var regionSel = document.getElementById("filter-region");
    var yearSel = document.getElementById("filter-year");
    var halfSel = document.getElementById("filter-half");
    var jobSel = document.getElementById("filter-job");
    var resetBtn = document.getElementById("filter-reset");

    regionSel.addEventListener("change", function () {
      state.region = regionSel.value;
      renderFilteredTabs();
    });
    yearSel.addEventListener("change", function () {
      state.year = yearSel.value;
      renderFilteredTabs();
    });
    halfSel.addEventListener("change", function () {
      state.half = halfSel.value;
      renderFilteredTabs();
    });
    jobSel.addEventListener("change", function () {
      state.job = jobSel.value;
      renderWrong();
    });
    resetBtn.addEventListener("click", function () {
      state.region = "all";
      state.year = "all";
      state.half = "all";
      state.job = "all";
      regionSel.value = "all";
      yearSel.value = "all";
      halfSel.value = "all";
      jobSel.value = "all";
      renderFilteredTabs();
    });

    var revSel = document.getElementById("rev-share");
    revSel.addEventListener("change", function () {
      state.revShare = Number(revSel.value);
      renderRepairFair();
    });

    var wPain = document.getElementById("w-pain");
    var wCrowding = document.getElementById("w-crowding");
    var wTargets = document.getElementById("w-targets");
    var wWalkable = document.getElementById("w-walkable");
    var wReset = document.getElementById("weights-reset");

    function onWeightChange() {
      state.weights.pain = Number(wPain.value);
      state.weights.crowding = Number(wCrowding.value);
      state.weights.targets = Number(wTargets.value);
      state.weights.walkable = Number(wWalkable.value);
      renderStartStacked();
    }

    wPain.addEventListener("input", onWeightChange);
    wCrowding.addEventListener("input", onWeightChange);
    wTargets.addEventListener("input", onWeightChange);
    wWalkable.addEventListener("input", onWeightChange);

    wReset.addEventListener("click", function () {
      state.weights = {
        pain: DEFAULT_WEIGHTS.pain,
        crowding: DEFAULT_WEIGHTS.crowding,
        targets: DEFAULT_WEIGHTS.targets,
        walkable: DEFAULT_WEIGHTS.walkable
      };
      wPain.value = String(DEFAULT_WEIGHTS.pain);
      wCrowding.value = String(DEFAULT_WEIGHTS.crowding);
      wTargets.value = String(DEFAULT_WEIGHTS.targets);
      wWalkable.value = String(DEFAULT_WEIGHTS.walkable);
      renderStartStacked();
    });
  }

  function showFetchError() {
    var loading = document.getElementById("dash-loading");
    var app = document.getElementById("dash-app");
    var err = document.getElementById("dash-error");
    if (loading) loading.hidden = true;
    if (app) app.hidden = true;
    if (err) {
      err.textContent = ERROR_MESSAGE;
      err.hidden = false;
    }
  }

  function init() {
    var app = document.getElementById("dash-app");
    if (!app) return;

    Promise.all([
      fetchCSV("fact_review.csv"),
      fetchCSV("dim_year.csv"),
      fetchCSV("bridge_review_topic.csv"),
      fetchCSV("dim_topic.csv"),
      fetchCSV("fact_disputed_item.csv"),
      fetchCSV("dim_item.csv"),
      fetchCSV("dim_workshop.csv"),
      fetchCSV("dim_region.csv"),
      fetchCSV("ranges.csv"),
      fetchCSV("region_score.csv"),
      fetchCSV("messaging_setups.csv"),
      fetchCSV("price_test.csv"),
      fetchCSV("trends_season.csv"),
      fetchCSV("trends_related.csv"),
      fetchCSV("trends_compare.csv")
    ]).then(function (results) {
      db = buildIndex({
        factReview: results[0],
        dimYear: results[1],
        bridgeTopic: results[2],
        dimTopic: results[3],
        factItem: results[4],
        dimItem: results[5],
        dimWorkshop: results[6],
        dimRegion: results[7],
        ranges: results[8],
        regionScore: results[9],
        setups: results[10],
        priceTest: results[11],
        trendsSeason: results[12],
        trendsRelated: results[13],
        trendsCompare: results[14]
      });

      var loading = document.getElementById("dash-loading");
      if (loading) loading.hidden = true;
      app.hidden = false;

      initTabs();
      initControls();
      renderFilteredTabs();
      renderRepairFair();
      renderStartTop2();
      renderStartStacked();
      renderPrice();
      renderSearch();
    }).catch(function () {
      showFetchError();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
