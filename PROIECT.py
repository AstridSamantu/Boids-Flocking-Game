import pygame
import random
import math

# Screen dimensions
WIDTH, HEIGHT = 800, 600

# Colors
BACKGROUND_COLOR = (30, 30, 30)
PREY_COLOR = (0, 255, 0)
PREDATOR_COLOR = (255, 0, 0)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Predator-Prey Simulation")
clock = pygame.time.Clock()

class Food:
    def __init__(self, position=None):
        if position is None:
            self.position = pygame.math.Vector2(random.uniform(0, WIDTH), random.uniform(0, HEIGHT))
        else:
            self.position = position
        self.energy_value = 25
        self.size = 3
        self.age = 0
        self.max_age = 400

    def update(self):
        self.age += 1
        if self.age > self.max_age:
            return "decay"
        return "alive"

    def draw(self):
        age_ratio = self.age / self.max_age
        color = (100, 100, 255 - int(age_ratio * 100))
        pygame.draw.circle(screen, color, (int(self.position.x), int(self.position.y)), self.size)

class Obstacle:
    def __init__(self):
        self.position = pygame.math.Vector2(random.uniform(0, WIDTH), random.uniform(0, HEIGHT))
        self.radius = random.randint(20, 50)
        
    def draw(self):
        pygame.draw.circle(screen, (100, 100, 100), (int(self.position.x), int(self.position.y)), self.radius)
        pygame.draw.circle(screen, (80, 80, 80), (int(self.position.x), int(self.position.y)), self.radius, 2)

class Prey:
    def __init__(self):
        self.position = pygame.math.Vector2(random.uniform(0, WIDTH), random.uniform(0, HEIGHT))
        self.velocity = pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1)).normalize()
        self.base_speed = 2   
        self.speed = self.base_speed
        self.vision_radius = 50
        self.trail = []
        self.energy = 200
        self.max_energy = 200
        self.energy_decay_rate = 0.2
        self.reproduction_threshold = 120
        self.reproduction_cost = 50
        self.age = 0
        self.max_age = 800
        self.size = 4
        self.reproduction_cooldown = 0  # prevent immediate reproduction
        self.gender = random.choice(['male', 'female'])
        self.flock_mates = []  

    def update(self, predators, prey_list, food_list, obstacles):
        self.age += 1
        self.energy -= self.energy_decay_rate
        
        # Update cooldown
        if self.reproduction_cooldown > 0:
            self.reproduction_cooldown -= 1
        
        if self.energy <= 0 or self.age > self.max_age:
            return "die"
        
        self.size = 4 + (self.energy / self.max_energy) * 2
        
        # Find nearby prey for flocking behavior
        self.flock_mates = []
        for other_prey in prey_list:
            if other_prey != self and self.position.distance_to(other_prey.position) < self.vision_radius:
                self.flock_mates.append(other_prey)
        
        # Calculate group size for speed adjustment
        group_size = len(self.flock_mates)
        
        if group_size > 0:
            self.speed = min(self.base_speed * 2, self.base_speed + (group_size * 0.1))
        else:
            self.speed = self.base_speed
        
        obstacle_avoided = False
        for obstacle in obstacles:
            distance = self.position.distance_to(obstacle.position)
            if distance < (obstacle.radius + 15):
                avoidance_direction = (self.position - obstacle.position).normalize()
                self.velocity = avoidance_direction
                obstacle_avoided = True
                break
        
        if not obstacle_avoided:
            if self.flock_mates:
                flock_velocity = self.calculate_flocking_behavior()
                # Blend fleeing and flocking behaviors
                nearest_predator = None
                min_distance = self.vision_radius

                for predator in predators:
                    distance = self.position.distance_to(predator.position)
                    if distance < min_distance:
                        min_distance = distance
                        nearest_predator = predator

                if nearest_predator:
                    flee_direction = (self.position - nearest_predator.position).normalize()
                    flee_weight = 1.5 - (min_distance / self.vision_radius)
                    self.velocity = (flee_direction * flee_weight + flock_velocity).normalize()
                else:
                    self.velocity = flock_velocity
            else:
                nearest_predator = None
                min_distance = self.vision_radius

                for predator in predators:
                    distance = self.position.distance_to(predator.position)
                    if distance < min_distance:
                        min_distance = distance
                        nearest_predator = predator

                if nearest_predator:
                    flee_direction = (self.position - nearest_predator.position).normalize()
                    self.velocity = flee_direction
                else:
                    self.velocity = self.velocity.rotate(random.uniform(-30, 30)).normalize()

        self.position += self.velocity * self.speed

        if self.position.x < 0 or self.position.x > WIDTH:
            self.velocity.x *= -1
        if self.position.y < 0 or self.position.y > HEIGHT:
            self.velocity.y *= -1

        self.position.x = max(0, min(self.position.x, WIDTH))
        self.position.y = max(0, min(self.position.y, HEIGHT))

        self.trail.append(self.position.copy())
        if len(self.trail) > 10:
            self.trail.pop(0)
            
        for food in food_list[:]:
            if self.position.distance_to(food.position) < (self.size + food.size):
                self.energy = min(self.max_energy, self.energy + food.energy_value)
                food_list.remove(food)
                break
            
        # Check for reproduction with a mate
        if (self.energy >= self.reproduction_threshold and 
            self.reproduction_cooldown == 0 and
            self.gender == 'female'): 
            mate = None
            for other_prey in prey_list:
                if (other_prey != self and 
                    other_prey.gender == 'male' and
                    other_prey.energy >= other_prey.reproduction_threshold and
                    other_prey.reproduction_cooldown == 0 and
                    self.position.distance_to(other_prey.position) < 30): 
                    mate = other_prey
                    break
            
            if mate:
                self.energy -= self.reproduction_cost
                mate.energy -= mate.reproduction_cost
                
                # Set cooldown for both parents
                self.reproduction_cooldown = 100  
                mate.reproduction_cooldown = 100
                
                return "reproduce"
            
        return "alive"

    def calculate_flocking_behavior(self):
        if not self.flock_mates:
            return self.velocity
        
        separation = pygame.math.Vector2(0, 0)
        alignment = pygame.math.Vector2(0, 0)
        cohesion = pygame.math.Vector2(0, 0)
        
        separation_count = 0
        alignment_count = 0
        cohesion_count = 0
        
        for mate in self.flock_mates:
            distance = self.position.distance_to(mate.position)
            
            if distance < 25:  # Personal space
                diff = self.position - mate.position
                diff = diff.normalize() / distance  
                separation += diff
                separation_count += 1
            
            alignment += mate.velocity
            alignment_count += 1
            
            cohesion += mate.position
            cohesion_count += 1
        
        final_velocity = self.velocity
        
        if separation_count > 0:
            separation = separation / separation_count
            final_velocity += separation * 1.5  # Strong separation
        
        if alignment_count > 0:
            alignment = alignment / alignment_count
            alignment = alignment.normalize()
            final_velocity += alignment * 1.0  # Moderate alignment
        
        if cohesion_count > 0:
            cohesion = cohesion / cohesion_count
            cohesion_direction = (cohesion - self.position).normalize()
            final_velocity += cohesion_direction * 1.0  # Moderate cohesion
        
        return final_velocity.normalize()

    def draw(self):
        if len(self.trail) > 1:
            pygame.draw.lines(screen, PREY_COLOR, False, [(int(p.x), int(p.y)) for p in self.trail], 1)
        
        color_intensity = min(255, int(155 + (self.energy / self.max_energy) * 100))
        energy_color = (0, color_intensity, 0)
        pygame.draw.circle(screen, energy_color, (int(self.position.x), int(self.position.y)), int(self.size))
        
        # Draw gender indicator
        gender_color = (255, 255, 0) if self.gender == 'male' else (255, 192, 203)  # Yellow for male, Pink for female
        gender_pos = (int(self.position.x), int(self.position.y - self.size - 8))
        pygame.draw.circle(screen, gender_color, gender_pos, 2)
        
        bar_width = 20
        bar_height = 3
        energy_ratio = self.energy / self.max_energy
        pygame.draw.rect(screen, (100, 100, 100), 
                        (int(self.position.x - bar_width/2), int(self.position.y - self.size - 5), 
                         bar_width, bar_height))
        pygame.draw.rect(screen, (0, 255, 0), 
                        (int(self.position.x - bar_width/2), int(self.position.y - self.size - 5), 
                         int(bar_width * energy_ratio), bar_height))
        
        # Draw group size indicator
        if len(self.flock_mates) > 0:
            group_text = pygame.font.SysFont(None, 16).render(str(len(self.flock_mates)), True, (200, 200, 200))
            screen.blit(group_text, (int(self.position.x + self.size + 2), int(self.position.y - 5)))

class Predator:
    def __init__(self):
        self.position = pygame.math.Vector2(random.uniform(0, WIDTH), random.uniform(0, HEIGHT))
        angle = random.uniform(0, 2 * math.pi)
        self.velocity = pygame.math.Vector2(math.cos(angle), math.sin(angle))
        self.speed = 3
        self.trail = []
        self.energy = 200
        self.max_energy = 200
        self.energy_decay_rate = 0.4
        self.reproduction_threshold = 120
        self.reproduction_cost = 60
        self.age = 0
        self.max_age = 800
        self.hunger_threshold = 60
        self.vision_radius = 100
        self.reproduction_cooldown = 0  #prevent immediate re-reproduction
        self.gender = random.choice(['male', 'female']) 

    def update(self, prey_list, obstacles):
        self.age += 1
        self.energy -= self.energy_decay_rate
        
        # Update cooldown
        if self.reproduction_cooldown > 0:
            self.reproduction_cooldown -= 1
        
        if self.energy <= 0 or self.age > self.max_age:
            return "die"
            
        obstacle_avoided = False
        for obstacle in obstacles:
            distance = self.position.distance_to(obstacle.position)
            if distance < (obstacle.radius + 20):
                avoidance_direction = (self.position - obstacle.position).normalize()
                self.velocity = avoidance_direction
                obstacle_avoided = True
                self.position += self.velocity * self.speed
                break
        
        hunting_success = False
        
        if not obstacle_avoided and prey_list:
            nearest_prey = None
            min_distance = float('inf')
            
            for prey in prey_list:
                distance = self.position.distance_to(prey.position)
                if distance < min_distance and distance < self.vision_radius:
                    min_distance = distance
                    nearest_prey = prey

            if nearest_prey:
                direction = (nearest_prey.position - self.position).normalize()
                self.velocity = direction
                
                current_speed = self.speed
                if self.energy < self.hunger_threshold:
                    current_speed = self.speed * 1.5
                    
                self.position += self.velocity * current_speed
                hunting_success = True

        if not hunting_success and not obstacle_avoided:
            self.velocity = self.velocity.rotate(random.uniform(-45, 45)).normalize()
            self.position += self.velocity * self.speed

        if self.position.x < 0 or self.position.x > WIDTH:
            self.velocity.x *= -1
        if self.position.y < 0 or self.position.y > HEIGHT:
            self.velocity.y *= -1

        self.position.x = max(0, min(self.position.x, WIDTH))
        self.position.y = max(0, min(self.position.y, HEIGHT))
        
        self.trail.append(self.position.copy())
        if len(self.trail) > 10:
            self.trail.pop(0)
            
        # Check for reproduction with a mate
        if (self.energy >= self.reproduction_threshold and 
            self.reproduction_cooldown == 0 and
            self.gender == 'female'): 
            mate = None
            for other_predator in predator_list:
                if (other_predator != self and 
                    other_predator.gender == 'male' and
                    other_predator.energy >= other_predator.reproduction_threshold and
                    other_predator.reproduction_cooldown == 0 and
                    self.position.distance_to(other_predator.position) < 50): 
                    mate = other_predator
                    break
            
            if mate:
                self.energy -= self.reproduction_cost
                mate.energy -= mate.reproduction_cost
                
                self.reproduction_cooldown = 200 
                mate.reproduction_cooldown = 200
                
                return "reproduce"
            
        return "alive"

    def draw(self):
        if len(self.trail) > 1:
            pygame.draw.lines(screen, PREDATOR_COLOR, False, [(int(p.x), int(p.y)) for p in self.trail], 1)
            
        angle = self.velocity.angle_to(pygame.math.Vector2(1, 0))

        base_size = 10
        size_multiplier = 0.5 + (self.energy / self.max_energy) * 0.5
        
        point_list = [
            pygame.math.Vector2(10 * size_multiplier, 0),
            pygame.math.Vector2(-5 * size_multiplier, -5 * size_multiplier),
            pygame.math.Vector2(-5 * size_multiplier, 5 * size_multiplier),
        ]

        rotated_point_list = [self.position + p.rotate(-angle) for p in point_list]

        if self.energy < self.hunger_threshold:
            color = (255, 165, 0)
        else:
            color = PREDATOR_COLOR
            
        pygame.draw.polygon(screen, color, rotated_point_list)
        
        # Draw gender indicator
        gender_color = (255, 255, 0) if self.gender == 'male' else (255, 192, 203)  # Yellow for male, Pink for female
        gender_pos = (int(self.position.x), int(self.position.y - 8 * size_multiplier - 5))
        pygame.draw.circle(screen, gender_color, gender_pos, 2)
        
        bar_width = 20
        bar_height = 3
        energy_ratio = self.energy / self.max_energy
        pygame.draw.rect(screen, (100, 100, 100), 
                        (int(self.position.x - bar_width/2), int(self.position.y - 8 * size_multiplier), 
                         bar_width, bar_height))
        pygame.draw.rect(screen, (255, 0, 0), 
                        (int(self.position.x - bar_width/2), int(self.position.y - 8 * size_multiplier), 
                         int(bar_width * energy_ratio), bar_height))

class Statistics:
    def __init__(self):
        self.prey_population = []
        self.predator_population = []
        self.food_count = []
        self.generations = 0
        
    def update(self, prey_count, predator_count, food_count):
        self.prey_population.append(prey_count)
        self.predator_population.append(predator_count)
        self.food_count.append(food_count)
        self.generations += 1
        
        if len(self.prey_population) > 200:
            self.prey_population.pop(0)
            self.predator_population.pop(0)
            self.food_count.pop(0)
            
    def draw_graph(self, screen):
        graph_width = 300
        graph_height = 150
        graph_x = WIDTH - graph_width - 10
        graph_y = HEIGHT - graph_height - 10
        
        pygame.draw.rect(screen, (40, 40, 40), (graph_x, graph_y, graph_width, graph_height))
        pygame.draw.rect(screen, (80, 80, 80), (graph_x, graph_y, graph_width, graph_height), 1)
        
        if len(self.prey_population) < 2:
            return
            
        max_pop = max(max(self.prey_population), max(self.predator_population), max(self.food_count), 1)
        
        for i in range(1, len(self.prey_population)):
            x1 = graph_x + (i-1) * (graph_width / len(self.prey_population))
            y1 = graph_y + graph_height - (self.prey_population[i-1] / max_pop) * graph_height
            x2 = graph_x + i * (graph_width / len(self.prey_population))
            y2 = graph_y + graph_height - (self.prey_population[i] / max_pop) * graph_height
            pygame.draw.line(screen, PREY_COLOR, (x1, y1), (x2, y2), 2)
            
        for i in range(1, len(self.predator_population)):
            x1 = graph_x + (i-1) * (graph_width / len(self.predator_population))
            y1 = graph_y + graph_height - (self.predator_population[i-1] / max_pop) * graph_height
            x2 = graph_x + i * (graph_width / len(self.predator_population))
            y2 = graph_y + graph_height - (self.predator_population[i] / max_pop) * graph_height
            pygame.draw.line(screen, PREDATOR_COLOR, (x1, y1), (x2, y2), 2)
            
        for i in range(1, len(self.food_count)):
            x1 = graph_x + (i-1) * (graph_width / len(self.food_count))
            y1 = graph_y + graph_height - (self.food_count[i-1] / max_pop) * graph_height
            x2 = graph_x + i * (graph_width / len(self.food_count))
            y2 = graph_y + graph_height - (self.food_count[i] / max_pop) * graph_height
            pygame.draw.line(screen, (100, 100, 255), (x1, y1), (x2, y2), 1)
            
        font = pygame.font.SysFont(None, 18)
        prey_legend = font.render('Prey', True, PREY_COLOR)
        predator_legend = font.render('Predators', True, PREDATOR_COLOR)
        food_legend = font.render('Food', True, (100, 100, 255))
        
        screen.blit(prey_legend, (graph_x + 5, graph_y + 5))
        screen.blit(predator_legend, (graph_x + 5, graph_y + 25))
        screen.blit(food_legend, (graph_x + 5, graph_y + 45))

def spawn_food(food_list, spawn_rate=0.15):
    if random.random() < spawn_rate:
        food_list.append(Food())

def draw_legend():
    font = pygame.font.SysFont(None, 24)
    prey_text = font.render('Prey (Green) - Press P to add', True, PREY_COLOR)
    predator_text = font.render('Predator (Red) - Press O to add', True, PREDATOR_COLOR)
    food_text = font.render('Food (Blue) - Press F to add', True, (100, 100, 255))
    obstacle_text = font.render('Obstacles - Press B to add', True, (100, 100, 100))
    controls_text = font.render('Space: Pause/Resume | R: Reset', True, (200, 200, 200))
    
    screen.blit(prey_text, (10, 10))
    screen.blit(predator_text, (10, 30))
    screen.blit(food_text, (10, 50))
    screen.blit(obstacle_text, (10, 70))
    screen.blit(controls_text, (10, 100))
    
def draw_stats(stats, prey_list, predator_list, food_list):
    font = pygame.font.SysFont(None, 24)
    
    prey_count_text = font.render(f'Prey: {len(prey_list)}', True, (200, 200, 200))
    predator_count_text = font.render(f'Predators: {len(predator_list)}', True, (200, 200, 200))
    food_count_text = font.render(f'Food: {len(food_list)}', True, (200, 200, 200))
    generation_text = font.render(f'Generation: {stats.generations}', True, (200, 200, 200))
    
    screen.blit(prey_count_text, (WIDTH - 200, 10))
    screen.blit(predator_count_text, (WIDTH - 200, 30))
    screen.blit(food_count_text, (WIDTH - 200, 50))
    screen.blit(generation_text, (WIDTH - 200, 70))
    
    # Calculate average energy
    avg_prey_energy = sum(prey.energy for prey in prey_list) / max(1, len(prey_list))
    avg_predator_energy = sum(predator.energy for predator in predator_list) / max(1, len(predator_list))
    
    energy_text1 = font.render(f'Avg Prey Energy: {avg_prey_energy:.1f}', True, (200, 200, 200))
    energy_text2 = font.render(f'Avg Pred Energy: {avg_predator_energy:.1f}', True, (200, 200, 200))
    
    # Position energy stats 
    screen.blit(energy_text1, (WIDTH - 200, 100))
    screen.blit(energy_text2, (WIDTH - 200, 120))


prey_list = [Prey() for _ in range(25)]
predator_list = [Predator() for _ in range(2)]
food_list = [Food() for _ in range(40)]
obstacle_list = [Obstacle() for _ in range(5)]
stats = Statistics()
paused = False

running = True
while running:
    clock.tick(60)
    screen.fill(BACKGROUND_COLOR)
    
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_p:
                prey_list.append(Prey())
            elif event.key == pygame.K_o:
                predator_list.append(Predator())
            elif event.key == pygame.K_f:
                food_list.append(Food())
            elif event.key == pygame.K_b:
                obstacle_list.append(Obstacle())
            elif event.key == pygame.K_SPACE:
                paused = not paused
            elif event.key == pygame.K_r:
                prey_list = [Prey() for _ in range(25)]
                predator_list = [Predator() for _ in range(2)]
                food_list = [Food() for _ in range(40)]
                obstacle_list = [Obstacle() for _ in range(5)]
                stats = Statistics()
    
    if not paused:
        for food in food_list[:]:
            if food.update() == "decay":
                food_list.remove(food)
        
        spawn_food(food_list)
        
        # Update prey and handle deaths/reproduction
        new_prey = []
        dead_prey = []
        for prey in prey_list[:]:
            result = prey.update(predator_list, prey_list, food_list, obstacle_list)
            if result == "die":
                dead_prey.append(prey)
            elif result == "reproduce":
                angle = random.uniform(0, 2 * math.pi)
                distance = 20
                offset = pygame.math.Vector2(math.cos(angle) * distance, math.sin(angle) * distance)
                new_position = prey.position + offset
                new_position.x = max(10, min(new_position.x, WIDTH - 10))
                new_position.y = max(10, min(new_position.y, HEIGHT - 10))
                
                offspring = Prey()
                offspring.position = new_position
                offspring.energy = (prey.energy + prey.max_energy) / 4  # Average of parents energy
                new_prey.append(offspring)
        
        for prey in dead_prey:
            prey_list.remove(prey)
            food_list.append(Food(prey.position))
        
        # Update predators and handle deaths/reproduction
        new_predators = []
        dead_predators = []
        for predator in predator_list[:]:
            result = predator.update(prey_list, obstacle_list)
            if result == "die":
                dead_predators.append(predator)
            elif result == "reproduce":
                angle = random.uniform(0, 2 * math.pi)
                distance = 25
                offset = pygame.math.Vector2(math.cos(angle) * distance, math.sin(angle) * distance)
                new_position = predator.position + offset
                new_position.x = max(10, min(new_position.x, WIDTH - 10))
                new_position.y = max(10, min(new_position.y, HEIGHT - 10))
                
                offspring = Predator()
                offspring.position = new_position
                offspring.energy = (predator.energy + predator.max_energy) / 4  # Average of parents' energy
                new_predators.append(offspring)
        
        for predator in dead_predators:
            predator_list.remove(predator)
        
        prey_list.extend(new_prey)
        predator_list.extend(new_predators)
        

        for predator in predator_list:
            for prey in prey_list[:]:
                if predator.position.distance_to(prey.position) < 8:
                    prey_list.remove(prey)
                    predator.energy = min(predator.max_energy, predator.energy + 40)
                    break
        
        stats.update(len(prey_list), len(predator_list), len(food_list))
    
    # Draw everything
    for obstacle in obstacle_list:
        obstacle.draw()
    
    for food in food_list:
        food.draw()
    
    for prey in prey_list:
        prey.draw()
    
    for predator in predator_list:
        predator.draw()
    
    # Draw UI
    draw_stats(stats, prey_list, predator_list, food_list)
    draw_legend()
    stats.draw_graph(screen)
    
    # Draw pause indicator
    if paused:
        font = pygame.font.SysFont(None, 72)
        pause_text = font.render('PAUSED', True, (255, 255, 255))
        screen.blit(pause_text, (WIDTH//2 - 80, HEIGHT//2 - 36))

    pygame.display.flip()

pygame.quit()