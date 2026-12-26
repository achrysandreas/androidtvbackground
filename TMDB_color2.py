# TMDB background generator using a colored background and vignetting effect
import requests
import numpy as np
import re
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from io import BytesIO
import os
import shutil
import textwrap
from datetime import datetime, timedelta
from dotenv import load_dotenv
load_dotenv(verbose=True)

TMDB_BEARER_TOKEN = os.getenv('TMDB_BEARER_TOKEN')
TMDB_BASE_URL = os.getenv('TMDB_BASE_URL')
LANGUAGE = os.getenv("TMDB_LANGUAGE", "en-US")

# Set your TMDB API Read Access Token key here
headers = {
    "accept": "application/json",
    "Authorization": f"Bearer {TMDB_BEARER_TOKEN}"
}


# Get current date in YYYYMMDD formaat
date_str = datetime.now().strftime("%Y%m%d")

# Set the number of movies and tvshows to get
numberofmovies = 10
numberoftvshows = 10

# TV Exclusion list - this filter will exclude TV shows from chosen countries that have a specific genre
tv_excluded_countries = ['jp', 'kr', 'cn', 'in']  # ISO 3166-1 alpha-2 codes lowercas, jp, kr, us for Japan, Korea, and the US
tv_excluded_genres = ['Horror']  # 'Horror' would filter all us horror movies

# Movie Exclusion list - this filter will exclude movies from chosen countries that have a specific genre
movie_excluded_countries = ['jp', 'kr', 'cn', 'in']  # ISO 3166-1 alpha-2 codes lowercas, jp, kr, us for Japan, Korea, and the US
movie_excluded_genres = ['Horror']  #  'Horror' would filter all us horror movies

# Keyword exclusion list - this filter will exclude movies or TV shows that contain a specific keyword in their TMDB profile
excluded_keywords = []  # like ['adult']

# Filter movies by release date and TV shows by last air date
max_air_date = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")  # specify the number of days since the movie release or the TV show last air date, shows before this date will be excluded

# Save font locally
#truetype_url = 'https://github.com/googlefonts/roboto/raw/main/src/hinted/Roboto-Regular.ttf'
#truetype_path = 'Roboto-Regular.ttf'
truetype_url = 'https://github.com/googlefonts/inter-gf-tight/raw/refs/heads/main/fonts/ttf/InterTight-Regular.ttf'
truetype_path = 'InterTight-Regular.ttf'
if not os.path.exists(truetype_path):
    try:
        response = requests.get(truetype_url, timeout=10)
        if response.status_code == 200:
            with open(truetype_path, 'wb') as f:
                f.write(response.content)
            print("InterTight-Regular font saved")
        else:
            print(f"Failed to download InterTight-Regular font. Status code: {response.status_code}")
    except Exception as e:
        print(f"An error occurred while downloading the InterTight-Regular font: {e}")

# Save font2 locally
truetype_url2 = 'https://github.com/googlefonts/inter-gf-tight/raw/refs/heads/main/fonts/ttf/InterTight-Light.ttf'
truetype_path2 = 'InterTight-Light.ttf'

if not os.path.exists(truetype_path2):
    try:
        response = requests.get(truetype_url2, timeout=10)
        if response.status_code == 200:
            with open(truetype_path2, 'wb') as f:
                f.write(response.content)
            print("InterTight-Light font saved")
        else:
            print(f"Failed to download InterTight-Thin font. Status code: {response.status_code}")
    except Exception as e:
        print(f"An error occurred while downloading the InterTight-Light font: {e}")
        

# Fetching genres for movies
genres_url = f'{TMDB_BASE_URL}/genre/movie/list?language={LANGUAGE}'
genres_response = requests.get(genres_url, headers=headers)
genres_data = genres_response.json()
movie_genres = {genre['id']: genre['name'] for genre in genres_data.get('genres', [])}

# Fetching genres for TV shows
genres_url = f'{TMDB_BASE_URL}/genre/tv/list?language={LANGUAGE}'
genres_response = requests.get(genres_url, headers=headers)
genres_data = genres_response.json()
tv_genres = {genre['id']: genre['name'] for genre in genres_data.get('genres', [])}

# Fetching TV show details
def get_tv_show_details(tv_id):
    tv_details_url = f'{TMDB_BASE_URL}/tv/{tv_id}?language={LANGUAGE}&append_to_response=details'
    tv_details_response = requests.get(tv_details_url, headers=headers)
    return tv_details_response.json()

# Fetching movie details
def get_movie_details(movie_id):
    movie_details_url = f'{TMDB_BASE_URL}/movie/{movie_id}?language={LANGUAGE}&append_to_response=details'
    movie_details_response = requests.get(movie_details_url, headers=headers)
    return movie_details_response.json()

# Function to fetch keywords for a movie
def get_movie_keywords(movie_id):
    keywords_url = f"{TMDB_BASE_URL}/movie/{movie_id}/keywords"
    response = requests.get(keywords_url, headers=headers)
    if response.status_code == 200:
        # Extract and return the names of the keywords
        return [keyword['name'].lower() for keyword in response.json().get('keywords', [])]
    return []

# Function to fetch keywords for a TV show
def get_tv_keywords(tv_id):
    keywords_url = f"{TMDB_BASE_URL}tv/{tv_id}/keywords"
    response = requests.get(keywords_url, headers=headers)
    if response.status_code == 200:
        return [keyword['name'].lower() for keyword in response.json().get('results', [])]
    return []

# Function to fetch watch providers for a movie
def get_movie_watch_providers_loop(movie_id):
    TARGET_REGION = "GB"

    watch_providers_url = f"{TMDB_BASE_URL}/movie/{movie_id}/watch/providers"
    response = requests.get(watch_providers_url, headers=headers)
    
    if response.status_code == 200:
        data = response.json()
        regional_data = data.get("results", {}).get(TARGET_REGION, {})
        
        # List fields we want to check (like categories of streaming/buying)
        categories = ["flatrate", "free"]    # ["flatrate", "buy", "rent", "free"]
        
        # Deep nested wildcard extraction:
        # 1. Loop through each category key in our list
        # 2. Grab the array of providers inside it safely (default to empty list if missing)
        # 3. Extract the provider name from every single item found
        all_provider_names = [
            provider["provider_name"]
            for category in categories
            for provider in regional_data.get(category, [])
        ]
        
        # Remove duplicates since a platform like Apple TV can be under both 'rent' and 'buy'
        # Remove platform tier suffixes like Ad supported
        suffixes = ("with Ads", "Amazon Channel", "Apple TV Channel", "Plus Premium")
        unique_providers = [i for i in list(set(all_provider_names)) if not i.endswith(suffixes)]

        return unique_providers
        
    else:
        print(f"Error fetching data: {response.status_code}")

# Function to fetch watch providers for a tv show
def get_tv_watch_providers_loop(tv_id):
    TARGET_REGION = "GB"
    
    watch_providers_url = f"{TMDB_BASE_URL}/tv/{tv_id}/watch/providers"
    response = requests.get(watch_providers_url, headers=headers)
    
    if response.status_code == 200:
        data = response.json()
        regional_data = data.get("results", {}).get(TARGET_REGION, {})
        
        # List fields we want to check (like categories of streaming/buying)
        categories = ["flatrate", "free"]    # ["flatrate", "buy", "rent", "free"]
        
        # Deep nested wildcard extraction:
        # 1. Loop through each category key in our list
        # 2. Grab the array of providers inside it safely (default to empty list if missing)
        # 3. Extract the provider name from every single item found
        all_provider_names = [
            provider["provider_name"]
            for category in categories
            for provider in regional_data.get(category, [])
        ]
        
        # Remove duplicates since a platform like Apple TV can be under both 'rent' and 'buy'
        # Remove platform tier suffixes like Ad supported
        suffixes = ("with Ads", "Amazon Channel", "Apple TV Channel", "Plus Premium")
        unique_providers = [i for i in list(set(all_provider_names)) if not i.endswith(suffixes)]

        return unique_providers
        
    else:
        print(f"Error fetching data: {response.status_code}")

# Filter criteria for movies
def should_exclude_movie(movie, movie_excluded_countries=movie_excluded_countries, movie_excluded_genres=movie_excluded_genres, excluded_keywords=excluded_keywords):
    # Check if the movie's country is in the excluded countries list
#    origin_countries = [c.lower() for c in movie.get('origin_country', [])]
#    print(f"Origin countries: {movie['title']} ({origin_countries})")
    
#   genres = [movie_genres.get(genre_id, '') for genre_id in movie.get('genre_ids', [])]
#   print(f"Genres: {movie['title']} ({genres})")
    
    # Fetch movie keywords
    movie_keywords = get_movie_keywords(movie['id']) if excluded_keywords else []

    # Fetch movie watch providers
    movie_watch_providers = get_movie_watch_providers_loop(movie['id'])
    if not movie_watch_providers:
        print(f"Exclude function: No watch providers for movie {movie['title']}")
        return True
    
    # Check release date
    release_date_str = movie.get('release_date')
    release_date = datetime.strptime(release_date_str, "%Y-%m-%d") if release_date_str else None
    
    # Exclusion logic by country and genre
#    for country in origin_countries:
#        if country in movie_excluded_countries:
#            excluded = movie_excluded_genres.get(country, [])
#            if excluded == ['*'] or any(genre in excluded for genre in genres):
#                return True

#    if any(genre in movie_excluded_genres for genre in genres):
#        return True
    
    # Exclusion by keyword or date
    if any(keyword in movie_keywords for keyword in excluded_keywords):
        return True
    
#    if release_date and release_date < max_air_date:
#        return True
        
    return False


# Filter criteria for TV shows
def should_exclude_tvshow(tvshow, tv_excluded_countries=tv_excluded_countries, tv_excluded_genres=tv_excluded_genres, excluded_keywords=excluded_keywords):
    # Ensure 'origin_country' is a list or string and get the country (case insensitive)
 #   origin_countries = [c.lower() for c in tvshow.get('origin_country', [])]
#    genres = [tv_genres.get(genre_id, '') for genre_id in tvshow.get('genre_ids', [])]

#    for country in origin_countries:
#        if country in tv_excluded_countries:
#            excluded = tv_excluded_genres.get(country, [])
#            if excluded == ['*'] or any(genre in excluded for genre in genres):
#                return True
#
#    excluded = tv_excluded_genres.get(country, [])
#
#    if excluded == ['*'] or any(genre in excluded for genre in genres):
#        return True

#    if any(genre in tv_excluded_genres for genre in genres):
#        return True
            
    # Fetch TV show keywords and check against the exclusion list
    tv_keywords = get_tv_keywords(tvshow['id']) if excluded_keywords else []
    if any(keyword in tv_keywords for keyword in excluded_keywords):
        return True

    # Fetch tv watch providers
    tv_watch_providers = get_tv_watch_providers_loop(tvshow['id'])
    if not tv_watch_providers:
        print(f"Exclude function: No watch providers for tv show {tvshow['name']}")
        return True
        
    # Check last air date
    last_air_date_str = get_tv_show_details(tvshow['id']).get('last_air_date')
    if last_air_date_str:
        try:
            last_air_date = datetime.strptime(last_air_date_str, "%Y-%m-%d")
        except ValueError:
            last_air_date = None
    else:
        last_air_date = None

    # Exclude if older than max_air_date
#    if last_air_date and last_air_date < max_air_date:
#        return True

    # Include future shows
 #   if last_air_date and last_air_date > datetime.now():
 #       return False

    return False

# Endpoint for trending shows
#trending_movies_url = f'{TMDB_BASE_URL}/trending/movie/week?language={LANGUAGE}'
#trending_tvshows_url = f'{TMDB_BASE_URL}/trending/tv/week?language={LANGUAGE}'

# Discover URLs
future_air_date = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
#tmdb_date = future_air_date.strftime("%Y-%m-%d")
tmdb_date = datetime.now().strftime("%Y-%m-%d")
print(
  f"[max_air_date] {max_air_date}, [tmdb_date] {tmdb_date}, [future_air_date] {future_air_date}"
)
trending_movies_url = f'{TMDB_BASE_URL}/discover/movie?without_genres=27|99&with_release_type=4|5|6&certification.lte=15&certification_country=GB&include_adult=false&include_video=false&with_origin_country=US|GB|CA|AU&language=en-US&region=GB&watch_region=GB&with_watch_monetization_types=flatrate|free&sort_by=popularity.desc&vote_average.gte=6&vote_count.gte=10&release_date.gte={max_air_date}&release_date.lte={tmdb_date}'    #&with_origin_country=US|GB|CA|AU&sort_by=primary_release_date.desc
trending_tvshows_url = f'{TMDB_BASE_URL}/discover/tv?without_genres=10766|10763|10767|10768|99&with_type=4|5|6&certification.lte=15&certification_country=GB&include_adult=false&include_video=false&with_origin_country=US|GB|CA|AU&language=en-US&region=GB&watch_region=GB&with_watch_monetization_types=flatrate|free&sort_by=popularity.desc&vote_average.gte=6&vote_count.gte=10&first_air_date.gte={max_air_date}&first_air_date.lte={tmdb_date}'   #&sort_by=first_air_date.desc&first_air_date.gte={max_air_date}&include_null_first_air_dates=false
##trending_tvshows_url = f'{TMDB_BASE_URL}/discover/tv?without_genres=10766|10763|10767|10768|99&with_type=4|5|6&certification.lte=15&certification_country=GB&include_adult=false&include_video=false&with_origin_country=US|GB|CA|AU&language=en-US&region=GB&sort_by=first_air_date.desc&vote_average.gte=6&first_air_date.lte={tmdb_date}'   #&sort_by=first_air_date.desc&first_air_date.gte={max_air_date}&include_null_first_air_dates=false

# Fetch more than required to allow filtering
initial_fetch_count = numberofmovies + 10  # Fetch 10 more to get at least 5 valid ones
trending_movies_response = requests.get(trending_movies_url, headers=headers)
all_movies = trending_movies_response.json().get('results', [])[:initial_fetch_count]

# Filter manually
valid_movies = []
for movie in all_movies:
    if not should_exclude_movie(movie):
        valid_movies.append(movie)
    else:
        print(f"Excluded Movie: {movie['title']} ({movie.get('origin_country')})")
    
    if len(valid_movies) >= numberofmovies:
        break

trending_movies = {'results': valid_movies}


# Fetching trending TV shows
initial_fetch_count = numberoftvshows + 10  # Fetch more than needed
trending_tvshows_response = requests.get(trending_tvshows_url, headers=headers)
all_tvshows = trending_tvshows_response.json().get('results', [])[:initial_fetch_count]

# Filter manually
valid_tvshows = []
for tvshow in all_tvshows:
    if not should_exclude_tvshow(tvshow):
        valid_tvshows.append(tvshow)
    if len(valid_tvshows) >= numberoftvshows:
        break
trending_tvshows = {'results': valid_tvshows}

# Create a directory to save the backgrounds and clear its contents if it exists

background_dir = "tmdb_backgrounds2"
if os.path.exists(background_dir):
    shutil.rmtree(background_dir)
os.makedirs(background_dir, exist_ok=True)

# Truncate overview
def truncate_overview(overview, max_chars):
    if len(overview) > max_chars:
        return overview[:max_chars]
    else:
        return overview

# Truncate
def truncate(overview, max_chars):
    if len(overview) > max_chars:
        return overview[:max_chars-3]
    else:
        return overview

# Resize image
def resize_image(image, height):
    ratio = height / image.height
    width = int(image.width * ratio)
    return image.resize((width, height))

def resize_logo(image, width, height):
    # Get the aspect ratio of the image
    aspect_ratio = image.width / image.height

    # Calculate new width and height to maintain aspect ratio
    new_width = width
    new_height = int(new_width / aspect_ratio)

    # If the calculated height is greater than the desired height,
    # recalculate the width to fit the desired height
    if new_height > height:
        new_height = height
        new_width = int(new_height * aspect_ratio)

    # Resize the image
    resized_img = image.resize((new_width, new_height))
    return resized_img


def vignette_side(h, w, fade_ratio=5, fade_power=5.0, position="bottom-left", offset_left=0, offset_bottom=0):    #values are overriden by calling function
    """
    Create a vignette mask for the given position.
    offset_left / offset_bottom allow shifting the start of the fade inward in pixels.
    """
    y, x = np.ogrid[0:h, 0:w]
    #rx, ry = w * fade_ratio, h * fade_ratio
    rx, ry = w * fade_ratio, h * (fade_ratio * 0.5)    #rx, ry = w * (fade_ratio * 1.5), h * fade_ratio  
    
    dist_x, dist_y = np.ones_like(x, dtype=np.float32), np.ones_like(y, dtype=np.float32)

    if "left" in position:
        dist_x = np.clip((x - offset_left) / rx, 0, 1)
    elif "right" in position:
        dist_x = np.clip((w - x) / rx, 0, 1)

    if "top" in position:
        dist_y = np.clip(y / ry, 0, 1)
    elif "bottom" in position:
        dist_y = np.clip((h - y - offset_bottom) / ry, 0, 1)

    if any(corner in position for corner in ["left", "right"]) and \
       any(corner in position for corner in ["top", "bottom"]):
        alpha = np.minimum(dist_x, dist_y)
    else:
        alpha = dist_x * dist_y

    alpha = (alpha ** fade_power * 255).astype(np.uint8)
    mask = Image.fromarray(alpha)
    return mask

def create_blurry_background(image, size=(3840, 2160), blur_radius=800, dither_strength=16):
    """
    Create a blurry canvas background from the input image, with strong noise to prevent banding.
    """
    bg = image.resize(size, Image.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    bg_array = np.array(bg).astype(np.float32)

    # Add dithering noise
    noise = np.random.uniform(-dither_strength, dither_strength, bg_array.shape)
    bg_array = np.clip(bg_array + noise, 0, 255).astype(np.uint8)
    bg_img = Image.fromarray(bg_array)

    # Detect uniformity
    gray = np.array(bg_img.convert("L"))
    is_uniform = gray.std() < 15  # threshold for "too uniform"

    if is_uniform:
        print("[Background] Detected uniform image, will soften vignette.")
    
    return bg_img, is_uniform

def generate_background_fast(input_img, target_width=3840):    #target_width=3840 default value, gets overriden by calling function
    # Step 1: Create blurry/dark canvas
    canvas_rgb, is_uniform = create_blurry_background(input_img, size=(3840, 2160), blur_radius=800)

    canvas_array = np.array(canvas_rgb).astype(np.float32)
    canvas_array = (canvas_array * 0.4).clip(0, 255).astype(np.uint8)  # darken
    canvas_rgb = Image.fromarray(canvas_array)

    canvas = Image.new("RGBA", canvas_rgb.size, (0, 0, 0, 255))
    canvas.paste(canvas_rgb, (0, 0))

    # Step 2: Resize input to target width
    w_percent = target_width / input_img.width
    new_size = (target_width, int(input_img.height * w_percent))
    img_resized = input_img.resize(new_size, Image.LANCZOS).convert("RGBA")

    # Step 3: Apply vignette
    h, w = img_resized.height, img_resized.width
    mask = vignette_side(
        h, w,
        fade_ratio=0.5,    #0.25. #size
        fade_power=1.75,    #2.5 1.75. #spread
        position="bottom-left",
        offset_left=0,    #original=0, last version=0-w/2, last last version 0-w/3
        offset_bottom=h/8    #150, last version h/5
    )
    mask = mask.filter(ImageFilter.GaussianBlur(radius=60))

    img_resized.putalpha(mask)

    # Step 4: Paste top-right
    canvas.paste(img_resized, (3840 - w, 0), img_resized)

    return canvas.convert("RGB")


def clean_filename(filename):
    # Remove problematic characters from the filename
    cleaned_filename = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)
    return cleaned_filename


# Fetch movie or TV show logo in English
#def get_logo(media_type, media_id, language):
#    # Prepare language code (fr-FR -> fr)
#    lang_code = language.split("-")[0]
#
#    # Build TMDB API URL
#    url = f"{TMDB_BASE_URL}/{media_type}/{media_id}/images?language={LANGUAGE}"
#    response = requests.get(url, headers=headers)
#    if response.status_code != 200:
#        return None
#
#    logos = response.json().get("logos", [])
#
#    # If no logos at all, try English fallback
#    if not logos:
#        url_en = f"{TMDB_BASE_URL}/{media_type}/{media_id}/images?language=en"
#        response_en = requests.get(url_en, headers=headers)
#        if response_en.status_code == 200:
#            logos_en = response_en.json().get("logos", [])
#            if logos_en:
#                return sorted(logos_en, key=lambda x: x.get("vote_average", 0), reverse=True)[0]["file_path"]
#        return None
#
#    # 1. Exact match for requested language
#    lang_match = [l for l in logos if l.get("iso_639_1") == LANGUAGE]
#    if lang_match:
#        # Pick highest rated
#        return sorted(lang_match, key=lambda x: x.get("vote_average", 0), reverse=True)[0]["file_path"]
#
#    # 4. Last fallback: best-rated logo overall
#    return sorted(logos, key=lambda x: x.get("vote_average", 0), reverse=True)[0]["file_path"]

###### START UPDATED LOGO FUNCTIONS

# Minimum perceived brightness (0-255) for an original logo to be readable on dark backgrounds.
# 175 allows pure white (255), light gray/silver (~190), gold/yellow (~210), and light pastels,
# while rejecting dark navy, dark red, black, and muddy colors.
#LIGHT_THRESHOLD = 100


def build_tmdb_image_url(file_path):
  """Ensures every TMDB file_path is converted to a full https://image.tmdb.org/t/p/original URL."""
  if not file_path:
    return None
  if file_path.startswith("http"):
    return file_path
  clean_path = file_path if file_path.startswith("/") else f"/{file_path}"
  return f"https://image.tmdb.org/t/p/original{clean_path}"


LIGHT_NEUTRAL_THRESHOLD = (
    210 #200  # Minimum average brightness for neutral white/silver logos (0-255) - Log: eff
)
LIGHT_COLOR_THRESHOLD = (
    165 #155  # Minimum blended brightness for neon/colored logos (0-255) - Log: lum
)
SATURATION_CUTOFF = 40  # Below this = neutral grey/white; above this = colored - Log: sat
DARK_PIXEL_LIMIT = 140  # Any pixel below this brightness counts as "dark/dull"
MAX_DARK_PIXEL_RATIO = (
    0.40 #0.03  # Reject if more than 8% of visible pixels are dark/dull - Log: dark %
)


def get_light_logo_score(file_path):
  if not file_path or file_path.endswith(".svg"):
    return -1

  url = build_tmdb_image_url(file_path)
  try:
    res = requests.get(url, timeout=10)
    res.raise_for_status()

    img = Image.open(BytesIO(res.content)).convert("RGBA")
    r, g, b, a = img.split()

    r_arr = np.array(r, dtype=float)
    g_arr = np.array(g, dtype=float)
    b_arr = np.array(b, dtype=float)
    a_arr = np.array(a)

    visible_mask = a_arr > 100
    if not np.any(visible_mask):
      return -1

    r_vis = r_arr[visible_mask]
    g_vis = g_arr[visible_mask]
    b_vis = b_arr[visible_mask]

    # Per-pixel perceived luminance & peak channel brightness
    luminance = 0.299 * r_vis + 0.587 * g_vis + 0.114 * b_vis
    rgb_max = np.maximum(np.maximum(r_vis, g_vis), b_vis)
    rgb_min = np.minimum(np.minimum(r_vis, g_vis), b_vis)
    pixel_brightness = (0.6 * luminance) + (0.4 * rgb_max)

    # 1. Dark-pixel ratio check: reject if >8% of visible pixels are dark/dull grey
    dark_pixel_ratio = float(np.mean(pixel_brightness < DARK_PIXEL_LIMIT))
    if dark_pixel_ratio > MAX_DARK_PIXEL_RATIO:
      print(
          f"[Logo Rejected] {file_path} has {dark_pixel_ratio:.1%} dark/grey"
          " pixels"
      )
      return -1

    # 2. Overall average checks
    avg_luminance = float(np.mean(luminance))
    avg_saturation = float(np.mean(rgb_max - rgb_min))
    effective_brightness = float(np.mean(pixel_brightness))

    if avg_saturation < SATURATION_CUTOFF:
      if avg_luminance < LIGHT_NEUTRAL_THRESHOLD:
        return -1
    else:
      if effective_brightness < LIGHT_COLOR_THRESHOLD:
        return -1

    print(
        f"[Logo Passed] {file_path} | eff={effective_brightness:.1f},"
        f" lum={avg_luminance:.1f}, sat={avg_saturation:.1f},"
        f" dark={dark_pixel_ratio:.1%}"
    )
    return effective_brightness

  except Exception as e:
    print(f"[Logo Score Error] URL={url} | Error={e}")
    return -1


def convert_logo_to_white(file_path):
  if not file_path or file_path.endswith(".svg"):
    return None

  url = build_tmdb_image_url(file_path)
  try:
    res = requests.get(url, timeout=10)
    res.raise_for_status()

    img = Image.open(BytesIO(res.content)).convert("RGBA")
    _, _, _, alpha = img.split()
    white_img = Image.new("RGBA", img.size, (255, 255, 255, 255))
    white_img.putalpha(alpha)
    return white_img
  except Exception as e:
    print(f"[Logo Convert Error] URL={url} | Error={e}")
    return None


def pick_best_light_logo(logo_list):
  """
    Checks logos in order of highest TMDB rating and returns the first one
    that meets LIGHT_THRESHOLD. Falls back to converting the top-rated logo to white.
    """
  if not logo_list:
    return None

  # Sort by TMDB vote_average descending so we check the highest-rated logos first
  sorted_logos = sorted(
      logo_list, key=lambda item: item.get("vote_average", 0), reverse=True
  )

  # 1. Return immediately on the first logo that passes the lightness threshold
  for logo in sorted_logos:
    fp = logo.get("file_path")
    score = get_light_logo_score(fp)
    if score > 0:
      full_url = build_tmdb_image_url(fp)
      print(f"[Logo Selected] First light original: {full_url} (score={score:.1f})")
      return full_url

  # 2. Fallback: None passed—convert the highest-rated logo (first in sorted_logos) to white
  best_dark_logo = next(iter(sorted_logos))
  dark_fp = best_dark_logo.get("file_path")
  print(f"[Logo Selected] Converting dark logo to white: {build_tmdb_image_url(dark_fp)}")
  return convert_logo_to_white(dark_fp)


def get_logo(media_type, media_id, language):
  lang_code, _, _ = language.partition("-")

  url = f"{TMDB_BASE_URL}/{media_type}/{media_id}/images"
  response = requests.get(url, headers=headers)
  if response.status_code != 200:
    print(f"[TMDB Images Error] {media_type}/{media_id}: HTTP {response.status_code}")
    return None

  logos = response.json().get("logos", [])
  if not logos:
    print(f"[TMDB Images] No logos returned for {media_type}/{media_id}")
    return None

  # 1. Exact match for requested language
  lang_match = [l for l in logos if l.get("iso_639_1") == lang_code]
  if lang_match:
    return pick_best_light_logo(lang_match)

  # 2. English fallback if requested language wasn't English
  if lang_code != "en":
    en_match = [l for l in logos if l.get("iso_639_1") == "en"]
    if en_match:
      return pick_best_light_logo(en_match)

  # 3. Last fallback: best light logo overall
  return pick_best_light_logo(logos)

###### END

def process_image(image_url, title, is_movie, genre, year, rating, duration=None, seasons=None):
    response = requests.get(image_url, timeout=10)
    if response.status_code == 200:
        input_img = Image.open(BytesIO(response.content))

        # Generate blurred/vignette background instead of static overlay
        bckg = generate_background_fast(input_img, target_width=3420)    #3840

        draw = ImageDraw.Draw(bckg)

        tmdblogo = Image.open(os.path.join(os.path.dirname(__file__), "tmdblogo.png"))
        #tmdblogo = Image.open(os.path.join(os.path.dirname(__file__), "tmdblogo.png")).convert("RGBA")
        
        # Fonts
        font_title = ImageFont.truetype(truetype_path, size=192)    #190
        font_overview = ImageFont.truetype(truetype_path, size=56)    #50
        font_metadata = ImageFont.truetype(truetype_path2, size=44)    #60        
        font_custom = ImageFont.truetype(truetype_path2, size=44)    #40

        shadow_color = "black"
        main_color = "white"
        overview_color = "white"
        metadata_color = "white"
        custom_color = "white"

        title_position = (200, 720)
        overview_position = (210, 1044)    #was 730
        shadow_offset = 1
        info_position = (210, 972)    #was 650
        line_spacing = 16

        # Wrap overview
        wrapped_overview = "\n".join(textwrap.wrap(overview, width=64, max_lines=3, placeholder=" ..."))
        lines = wrapped_overview.split("\n")

        # Compute height of one line using getbbox
        bbox = font_overview.getbbox("A")  # (left, top, right, bottom)
        line_height = bbox[3] - bbox[1]

        # Total height of wrapped summary
        summary_height = (line_height * len(lines)) + (line_spacing * (len(lines) - 1))

        custom_position =  (210, overview_position[1] + summary_height + 120)

        # Overview
        draw.text((overview_position[0] + shadow_offset, overview_position[1] + shadow_offset),
                  wrapped_overview, font=font_overview, fill=shadow_color, spacing=line_spacing)
        draw.text(overview_position, wrapped_overview, font=font_overview, fill=overview_color, spacing=line_spacing)

        # Metadata
        if is_movie:
            genre_text = genre
            additional_info = f"{duration}"
        else:
            genre_text = genre
            additional_info = f"{seasons} {'Season' if seasons == 1 else 'Seasons'}"

        rating_text = "TMDB " + str(rating)
        year_text = truncate(str(year), 7)
        info_text = f"{genre_text}  •  {year_text}  •  {additional_info}  •  {rating_text}"

        draw.text((info_position[0] + shadow_offset, info_position[1] + shadow_offset),
                  info_text, font=font_metadata, fill=shadow_color)
        draw.text(info_position, info_text, font=font_metadata, fill=metadata_color)

        # Logo (same as your old code)
        if is_movie:
            logo_path = get_logo("movie", movie['id'], language="en")
        else:
            logo_path = get_logo("tv", tvshow['id'], language="en")

        logo_drawn = False

#### START UPDATED LOGO DRAW
                                
        if logo_path:
          try:
            if isinstance(logo_path, Image.Image):
              logo_image = logo_path
            else:
              logo_response = requests.get(logo_path, timeout=10)
              if logo_response.status_code != 200:
                raise Exception(
                    f"HTTP {logo_response.status_code} fetching {logo_path}"
                )
              logo_image = Image.open(BytesIO(logo_response.content))
        
            logo_image = resize_logo(logo_image, 1000, 500)
            _, info_y = info_position
            logo_position = (210, info_y - logo_image.height - 24)
            logo_image = logo_image.convert("RGBA")
            bckg.paste(logo_image, logo_position, logo_image)
            logo_drawn = True
        
          except Exception as e:
            print(f"Failed to draw logo for {title}: {e}")

#### END
        
#        if logo_path:
#            logo_url = f"https://image.tmdb.org/t/p/original{logo_path}"
#            logo_response = requests.get(logo_url)
#            if logo_response.status_code == 200:
#                try:
#                    logo_image = Image.open(BytesIO(logo_response.content))
#                    logo_image = resize_logo(logo_image, 1000, 500)
#                    logo_position = (210, info_position[1] - logo_image.height - 24)
#                    logo_image = logo_image.convert('RGBA')
#                    bckg.paste(logo_image, logo_position, logo_image)
#                    logo_drawn = True
#                except Exception as e:
#                    print(f"Failed to draw logo for {title}: {e}")

        if not logo_drawn:
            draw.text((title_position[0] + shadow_offset, title_position[1] + shadow_offset),
                      title, font=font_title, fill=shadow_color)
            draw.text(title_position, title, font=font_title, fill=main_color)

        # Custom text
        draw.text((custom_position[0] + shadow_offset, custom_position[1] + shadow_offset),
                  custom_text, font=font_custom, fill=shadow_color)
        draw.text(custom_position, custom_text, font=font_custom, fill=custom_color)

#        bckg.paste(tmdblogo, (608, custom_position[1] + 18), tmdblogo)    #was 680, custom_position[1] + 20

        # Save
        filename = os.path.join(background_dir, f"{clean_filename(title)}.jpg")
        bckg = bckg.convert('RGB')
        bckg.save(filename)
        print(f"Image saved: {filename}")
    else:
        print(f"Failed to download background for {title}")


# Process each trending movie

for movie in trending_movies.get('results', []):
    if should_exclude_movie(movie):
        print(f"Excluded Movie: {movie['title']} ({movie.get('origin_country')})")
        continue
            
    # Extract movie details
    title = movie['title']
    overview = movie['overview']
    year = movie['release_date']
    rating = round(movie['vote_average'], 1)
    genre = ', '.join([movie_genres[genre_id] for genre_id in movie['genre_ids']])
    
    # Fetch movie watch providers
    movie_watch_providers = get_movie_watch_providers_loop(movie['id'])

    # Fetch movie watch providers
    movie_watch_providers = ', '.join(watch_provider for watch_provider in get_movie_watch_providers_loop(movie['id']))
    if movie_watch_providers:
        custom_text = f"Available on {movie_watch_providers}"
        print(f"Process movie: Watch providers: {movie['title']} ({movie_watch_providers})")
#    else:
#        custom_text = ""
#        print(f"Process movie: No watch providers for movie {movie['id']}")
        
    # Fetch additional movie details
    movie_details = get_movie_details(movie['id'])
    duration = movie_details.get('runtime', 0)
        
    # Format duration as hours and minutes
    if duration:
        hours = duration // 60
        minutes = duration % 60
        duration = f"{hours}h{minutes}min"
    else:
        duration = "N/A"

    # Check if backdrop image is available
    backdrop_path = movie['backdrop_path']

    if backdrop_path:
        # Construct image URL
        image_url = f"https://image.tmdb.org/t/p/original{backdrop_path}"
        # Process the image
        process_image(image_url, title, is_movie=True, genre=genre, year=year, rating=rating, duration=duration)
    else:
        # Print error message if no backdrop image found
        print(f"No backdrop image found for {title}")

# Process trending TV shows
for tvshow in trending_tvshows.get('results', []):

    if should_exclude_tvshow(tvshow):
        print(f"Excluded TV Show: {tvshow['name']} ({tvshow.get('origin_country')})")
        continue
    
    # Extract TV show details
    title = truncate_overview(tvshow['name'], 38)
    overview = tvshow['overview']
    year = tvshow['first_air_date']
    rating = round(tvshow['vote_average'], 1)
    genre = ', '.join([tv_genres[genre_id] for genre_id in tvshow['genre_ids']])

    # Fetch tv watch providers
    tv_watch_providers = ', '.join(watch_provider for watch_provider in get_tv_watch_providers_loop(tvshow['id']))
    if tv_watch_providers:
        custom_text = f"Available on {tv_watch_providers}"
        print(f"Process tv show: Watch providers: {tvshow['name']} ({tv_watch_providers})")
#    else:
#        custom_text = ""
#        print(f"Process tv show: No watch providers for tv show {tvshow['id']}")

    # Fetch additional TV show details
    tv_details = get_tv_show_details(tvshow['id'])
    seasons = tv_details.get('number_of_seasons', 0)

    # Check if backdrop image is available
    backdrop_path = tvshow['backdrop_path']

    if backdrop_path:
        # Construct image URL
        image_url = f"https://image.tmdb.org/t/p/original{backdrop_path}"

        # Process the image
        process_image(image_url, title, is_movie=False, genre=genre, year=year, rating=rating, seasons=seasons)
    else:
        # Print error message if no backdrop image found
        print(f"No backdrop image found for {title}")
